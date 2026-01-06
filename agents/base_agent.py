"""基础智能体类"""
from abc import ABC, abstractmethod
import sys
import threading
import time
import os
import json
import datetime
from typing import List, Dict, Optional, Callable

from langchain_openai import ChatOpenAI
from openai import (
    BadRequestError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    InternalServerError,
)
try:
    from langchain_core.messages import (
        HumanMessage,
        SystemMessage,
        AIMessage,
        AIMessageChunk,
    )
except ImportError:
    # 兼容旧版本
    from langchain.schema import HumanMessage, SystemMessage, AIMessage  # type: ignore[import-not-found]
    try:
        from langchain.schema import AIMessageChunk  # type: ignore[import-not-found]
    except ImportError:
        AIMessageChunk = None  # type: ignore[misc,assignment]

from rag.retriever import LawRetriever
from config.settings import (
    API_MIN_REQUEST_INTERVAL,
    API_RETRY_ATTEMPTS,
    API_RETRY_BACKOFF_SECONDS,
    API_RETRY_MAX_WAIT,
    API_REQUEST_TIMEOUT,
)
from tenacity import (
    retry, 
    retry_if_exception_type, 
    stop_after_attempt, 
    wait_exponential_jitter,
    before_sleep_log,
    after_log,
)
import logging

# 设置tenacity日志
logger = logging.getLogger(__name__)


class RateLimiter:
    """简单的线程安全限速器，用于控制 API 调用频率"""

    def __init__(self, min_interval: float):
        self.min_interval = max(0.0, float(min_interval))
        self._lock = threading.Lock()
        self._next_allowed_time = 0.0

    def acquire(self):
        """在达到最小时间间隔前阻塞调用"""
        if self.min_interval <= 0:
            return

        while True:
            with self._lock:
                now = time.monotonic()
                if now >= self._next_allowed_time:
                    self._next_allowed_time = now + self.min_interval
                    return
                wait_time = self._next_allowed_time - now
            # 释放锁后再睡眠，避免阻塞其它线程
            if wait_time > 0:
                time.sleep(wait_time)
            else:
                # 理论上不会出现，但为安全起见加一层兜底
                time.sleep(self.min_interval)


class BaseAgent(ABC):
    """基础智能体抽象类"""

    _rate_limiter = RateLimiter(API_MIN_REQUEST_INTERVAL)
    _failure_log_dir = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "outputs", "api_failures"
    )

    def __init__(
        self,
        name: str,
        role: str,
        law_retriever: Optional[LawRetriever] = None,
        prompts: dict = {},
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        custom_llm: Optional[any] = None,  # 支持传入自定义 LLM 实例
    ):
        self.name = name
        self.role = role
        self.law_retriever = law_retriever
        self.prompts = prompts  # Store prompts
        
        # 如果传入了自定义 LLM 实例，直接使用
        if custom_llm is not None:
            self.llm = custom_llm
        else:
            # 支持传入模型配置，如果没有传入则使用环境变量
            # 优先级：传入参数 > 角色特定配置 > 通用配置
            if model or api_key or base_url:
                # 如果有任何参数被传入，则使用传入的参数
                model_name = model or "gpt-4"
                api_key_value = api_key or ""
                base_url_value = base_url
            else:
                # 否则使用角色特定配置
                from config.role_models import get_role_config
                role_config = get_role_config(role)
                model_name = role_config['model']
                api_key_value = role_config['api_key']
                base_url_value = role_config['base_url']
            
            self.llm = ChatOpenAI(
                model=model_name,
                api_key=api_key_value,
                base_url=base_url_value,
                temperature=0.90,
                timeout=API_REQUEST_TIMEOUT,
            )
        self.history = []  # 对话历史
        self.dispute_points: List[str] = []

    def _serialize_messages(self, messages: List) -> List[Dict]:
        serialized = []
        for msg in messages:
            serialized.append(
                {
                    "type": getattr(msg, "type", msg.__class__.__name__),
                    "content": getattr(msg, "content", ""),
                    "additional_kwargs": getattr(msg, "additional_kwargs", {}),
                }
            )
        return serialized

    def _record_failure_context(self, messages: List, reason: str):
        try:
            os.makedirs(self._failure_log_dir, exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            filename = f"{timestamp}_{self.name}_{reason}.json"
            payload = {
                "agent": self.name,
                "role": self.role,
                "reason": reason,
                "messages": self._serialize_messages(messages),
            }
            path = os.path.join(self._failure_log_dir, filename)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            # 记录失败不影响主流程
            pass

    def _invoke_llm(self, messages: List, silent: bool = False):
        """统一入口，加入限流与重试等控制逻辑
        
        Args:
            messages: 消息列表
            silent: 是否静默模式（不打印流式输出）
        """
        retryable_errors = (
            APIConnectionError,
            APITimeoutError,
            RateLimitError,
            InternalServerError,
        )

        def _do_invoke(callable_func: Callable[[], any]):
            if self._rate_limiter:
                self._rate_limiter.acquire()
            return callable_func()

        @retry(
            retry=retry_if_exception_type(retryable_errors),
            stop=stop_after_attempt(max(1, API_RETRY_ATTEMPTS)),
            wait=wait_exponential_jitter(
                initial=API_RETRY_BACKOFF_SECONDS,
                max=API_RETRY_MAX_WAIT,
            ),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            after=after_log(logger, logging.INFO),
            reraise=True,
        )
        def _retryable_invoke(callable_func: Callable[[], any]):
            try:
                return _do_invoke(callable_func)
            except KeyboardInterrupt:
                # KeyboardInterrupt 不应该被重试，直接抛出
                raise
            except retryable_errors as exc:
                attempt = getattr(_retryable_invoke.retry, "statistics", {}).get("attempt_number", 1)
                print(f"\n⚠️ API调用失败 (第{attempt}次尝试): {exc.__class__.__name__} - {str(exc)[:100]}")
                self._record_failure_context(messages, f"{exc.__class__.__name__}_attempt_{attempt}")
                raise

        try:
            return _retryable_invoke(lambda: self._stream_llm(messages, silent=silent))
        except KeyboardInterrupt:
            # KeyboardInterrupt 不应该被重试，直接抛出
            raise
        except BadRequestError as exc:
            error_text = str(exc)
            if "DataInspectionFailed" in error_text or "inappropriate content" in error_text:
                self._record_failure_context(messages, "data_inspection_failed_initial")
                safety_notice = HumanMessage(
                    content=(
                        "【合规提醒】请确保所有内容严格遵守中国及本平台的内容安全规范，"
                        "不得包含任何违反法律法规或平台政策的描述。"
                        "请以客观、专业、理性、温和的语言阐述法律观点。"
                    )
                )
                safe_messages = []
                if messages:
                    safe_messages.append(messages[0])
                    safe_messages.extend(messages[1:])
                safe_messages.insert(1, safety_notice)
                try:
                    return _retryable_invoke(lambda: self._stream_llm(safe_messages, silent=silent))
                except Exception as inner_exc:
                    self._record_failure_context(
                        safe_messages, f"retry_failed_{inner_exc.__class__.__name__}"
                    )
                    raise
            self._record_failure_context(messages, "bad_request_error_initial")
            raise
        except retryable_errors as exc:
            # 已经尝试过最大次数，tenacity 会抛出最后一次异常
            statistics = getattr(_retryable_invoke.retry, "statistics", {})
            attempt = statistics.get("attempt_number", max(1, API_RETRY_ATTEMPTS))
            print(f"\n❌ API调用失败，已达到最大重试次数 ({attempt}次): {exc.__class__.__name__}")
            self._record_failure_context(messages, f"{exc.__class__.__name__}_final_attempt_{attempt}")
            raise
        except Exception as exc:
            self._record_failure_context(messages, exc.__class__.__name__)
            raise

    def _stream_llm(self, messages: List, silent: bool = False):
        """以流式方式调用LLM并实时输出增量内容
        
        Args:
            messages: 消息列表
            silent: 是否静默模式（不打印流式输出）
        """
        if not hasattr(self.llm, "stream"):
            return self.llm.invoke(messages)

        final_chunk = None
        final_content_parts: List[str] = []
        thinking_counter = 0
        printed_thinking = False

        try:
            stream = self.llm.stream(messages)
        except Exception as e:
            print(f"⚠️ 警告：流式调用失败，切换到普通调用: {str(e)}")
            try:
                response = self.llm.invoke(messages)
                return response
            except Exception as invoke_error:
                print(f"⚠️ 警告：普通调用也失败: {str(invoke_error)}")
                # 返回一个默认的AIMessage以避免程序崩溃
                return AIMessage(content="")

        try:
            chunk_received = False
            for chunk in stream:
                if chunk is None:
                    continue
                chunk_received = True

                additional_kwargs = {}
                try:
                    additional_kwargs = getattr(chunk, "additional_kwargs", {}) or {}
                except Exception:
                    additional_kwargs = {}

                thinking_payload = additional_kwargs.get("reasoning") or additional_kwargs.get("thinking")
                if thinking_payload and not silent:
                    thinking_counter += 1
                    dots = "." * (thinking_counter % 10 + 1)
                    sys.stdout.write(f"\rthinking{dots}")
                    sys.stdout.flush()
                    printed_thinking = True

                chunk_text = ""
                try:
                    raw_content = getattr(chunk, "content", None)
                    if raw_content:
                        if isinstance(raw_content, str):
                            chunk_text = raw_content
                        elif isinstance(raw_content, list):
                            chunk_text = "".join(
                                part.get("text", "")
                                if isinstance(part, dict)
                                else str(getattr(part, "text", part))
                                for part in raw_content
                            )
                        else:
                            chunk_text = str(raw_content)
                except Exception:
                    chunk_text = ""

                if chunk_text:
                    if printed_thinking and not silent:
                        sys.stdout.write("\r")
                        sys.stdout.flush()
                        printed_thinking = False
                    # 只在非静默模式下打印流式输出
                    if not silent:
                        try:
                            sys.stdout.write(chunk_text)
                            sys.stdout.flush()
                        except Exception:
                            pass
                    final_content_parts.append(chunk_text)

                if chunk_text or thinking_payload:
                    if final_chunk is None:
                        final_chunk = chunk
                    else:
                        try:
                            final_chunk = final_chunk + chunk  # type: ignore[operator]
                        except Exception:
                            pass
            
            # 如果没有接收到任何块，尝试普通调用
            if not chunk_received:
                print(f"\n⚠️ 警告：流式调用没有接收到任何内容块，尝试普通调用")
                try:
                    response = self.llm.invoke(messages)
                    return response
                except Exception as invoke_error:
                    print(f"⚠️ 警告：普通调用也失败: {str(invoke_error)}")
                    return AIMessage(content="")
        except KeyboardInterrupt:
            # 如果是用户主动中断（Ctrl+C），直接抛出，不重试
            if printed_thinking:
                sys.stdout.write("\r")
                sys.stdout.flush()
            sys.stdout.write("\n")
            sys.stdout.flush()
            # 如果已经接收到部分内容，返回已接收的内容
            final_content = "".join(final_content_parts)
            if final_content:
                print(f"\n⚠️ 警告：流式响应被中断，但已接收到部分内容（{len(final_content)} 字符）")
                return AIMessage(content=final_content)
            # 如果没有内容，重新抛出 KeyboardInterrupt
            raise
        except (ConnectionError, OSError, IOError) as e:
            # 网络连接错误，如果已有部分内容则返回，否则抛出可重试错误
            if printed_thinking:
                sys.stdout.write("\r")
                sys.stdout.flush()
            sys.stdout.write("\n")
            sys.stdout.flush()
            final_content = "".join(final_content_parts)
            if final_content:
                print(f"\n⚠️ 警告：网络连接中断，但已接收到部分内容（{len(final_content)} 字符）")
                return AIMessage(content=final_content)
            # 如果没有内容，转换为 APIConnectionError 以便重试
            raise APIConnectionError(f"网络连接中断: {str(e)}") from e
        except ValueError as e:
            # 检查是否是"No generation chunks were returned"错误
            if "No generation chunks were returned" in str(e):
                print(f"\n⚠️ 警告：流式调用没有返回任何内容，尝试普通调用")
                try:
                    response = self.llm.invoke(messages)
                    return response
                except Exception as invoke_error:
                    print(f"⚠️ 警告：普通调用也失败: {str(invoke_error)}")
                    return AIMessage(content="")
            else:
                # 其他ValueError，如果已有部分内容则返回，否则重新抛出
                if printed_thinking:
                    sys.stdout.write("\r")
                    sys.stdout.flush()
                sys.stdout.write("\n")
                sys.stdout.flush()
                final_content = "".join(final_content_parts)
                if final_content:
                    print(f"\n⚠️ 警告：流式响应出错，但已接收到部分内容（{len(final_content)} 字符）")
                    return AIMessage(content=final_content)
                raise
        except Exception as e:
            # 其他异常，如果已有部分内容则返回，否则重新抛出
            if printed_thinking:
                sys.stdout.write("\r")
                sys.stdout.flush()
            sys.stdout.write("\n")
            sys.stdout.flush()
            final_content = "".join(final_content_parts)
            if final_content:
                print(f"\n⚠️ 警告：流式响应出错，但已接收到部分内容（{len(final_content)} 字符）")
                return AIMessage(content=final_content)
            raise

        if printed_thinking:
            sys.stdout.write("\r")
            sys.stdout.flush()

        if final_content_parts or thinking_counter:
            sys.stdout.write("\n")
            sys.stdout.flush()

        final_content = "".join(final_content_parts)

        if final_chunk is not None and hasattr(final_chunk, "to_message"):
            try:
                message = final_chunk.to_message()
                if (not getattr(message, "content", None)) and final_content:
                    message.content = final_content
                return message
            except Exception:
                pass

        return AIMessage(content=final_content)

    def retrieve_laws(self, query: str) -> str:
        """检索相关法条"""
        if self.law_retriever:
            return self.law_retriever.retrieve_laws(query)
        return ""

    def add_to_history(self, role: str, content: str):
        """添加到历史记录"""
        self.history.append({"role": role, "content": content})

    def get_history_text(self, history=None):
        """获取历史记录文本"""
        if history is None:
            history = self.history
        if not history:
            return "无历史记录"

        text = "历史对话记录：\n"
        for item in history:
            # 安全获取 role，如果不存在则跳过该项
            role = item.get('role', '')
            content = item.get('content', '')
            if role and content:
                text += f"\n[{role}]: {content}\n"
        return text

    def set_dispute_points(self, points: List[str]):
        """设置争议焦点列表，供辩论阶段引用"""
        self.dispute_points = points[:] if points else []
    
    @staticmethod
    def _extract_json_from_response(text: str) -> str:
        """从响应中提取JSON内容，移除代码块标记"""
        if not text:
            return text
        
        import re
        # 尝试提取代码块中的JSON（处理 ```json ... ``` 格式）
        code_block_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
        if code_block_match:
            json_text = code_block_match.group(1).strip()
            # 如果提取的内容仍然包含代码块标记，尝试提取第一个 { 到最后一个 } 之间的内容
            if '```' in json_text:
                brace_start = json_text.find('{')
                brace_end = json_text.rfind('}')
                if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
                    json_text = json_text[brace_start:brace_end+1]
            return json_text
        
        # 如果没有代码块，尝试提取第一个 { 到最后一个 } 之间的内容
        brace_start = text.find('{')
        brace_end = text.rfind('}')
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            return text[brace_start:brace_end+1]
        
        # 如果没有找到JSON格式，返回空字符串而不是原始文本
        # 这样可以明确表示提取失败
        return ""

    @abstractmethod
    def process(self, input_data: Dict) -> str:
        """处理输入并返回输出"""
        pass
