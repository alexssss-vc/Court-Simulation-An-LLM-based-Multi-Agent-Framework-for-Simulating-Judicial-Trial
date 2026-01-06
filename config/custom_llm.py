"""自定义 LLM 客户端，支持 OpenRouter 等自定义 API"""
import httpx
import time
from typing import List, Dict, Any, Optional
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage


class CustomOpenRouterLLM:
    """
    自定义 OpenRouter LLM 客户端
    兼容 LangChain 的调用方式，使用 httpx 同步调用 API
    """
    
    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str,
        temperature: float = 0.9,
        timeout: float = 120.0,
        max_retries: int = 5,
        retry_delay: float = 2.0,
        extra_headers: Optional[Dict[str, str]] = None
    ):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.temperature = temperature
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.extra_headers = extra_headers or {}
        
        # 构建请求头
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            **self.extra_headers
        }
    
    def _convert_messages(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """将 LangChain 消息转换为 API 格式"""
        converted = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                converted.append({"role": "system", "content": msg.content})
            elif isinstance(msg, HumanMessage):
                converted.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                converted.append({"role": "assistant", "content": msg.content})
            else:
                # 默认作为 user 消息
                converted.append({"role": "user", "content": str(msg.content)})
        return converted
    
    def invoke(self, messages: List[BaseMessage]) -> AIMessage:
        """同步调用 API，带重试机制"""
        payload = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "temperature": self.temperature,
            "stream": False
        }
        
        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                # 使用同步 httpx 客户端
                with httpx.Client(verify=False, timeout=self.timeout) as client:
                    response = client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=self._headers
                    )
                    
                    if response.status_code != 200:
                        error_msg = f"API 调用失败: HTTP {response.status_code}: {response.text}"
                        print(f"⚠️ 第{attempt}次尝试失败: {error_msg}")
                        last_error = Exception(error_msg)
                        if attempt < self.max_retries:
                            wait_time = self.retry_delay * (2 ** (attempt - 1))  # 指数退避
                            print(f"   等待 {wait_time:.1f} 秒后重试...")
                            time.sleep(wait_time)
                            continue
                        raise last_error
                    
                    json_res = response.json()
                    
                    # 提取 data 层（兼容 OpenRouter 格式）
                    real_data = json_res.get("data", json_res)
                    
                    # 提取回复内容
                    choices = real_data.get("choices", [])
                    if not choices:
                        raise Exception("API 返回的 choices 为空")
                    
                    message = choices[0].get("message", {})
                    content = message.get("content", "")
                    
                    # 提取推理内容（兼容 DeepSeek/R1 格式）
                    reasoning_content = (
                        message.get("reasoning_content") or 
                        message.get("reasoning") or 
                        message.get("thought") or 
                        ""
                    )
                    
                    # 构造 additional_kwargs 用于传递推理内容
                    additional_kwargs = {}
                    if reasoning_content:
                        additional_kwargs["reasoning"] = reasoning_content
                    
                    # 提取 usage 信息
                    usage = real_data.get("usage", {})
                    if usage:
                        additional_kwargs["usage"] = {
                            "total_tokens": usage.get("total_tokens", 0),
                            "prompt_tokens": usage.get("prompt_tokens", 0),
                            "completion_tokens": usage.get("completion_tokens", 0),
                        }
                        # 提取推理 tokens
                        details = usage.get("completion_tokens_details", {})
                        if details:
                            additional_kwargs["usage"]["reasoning_tokens"] = details.get("reasoning_tokens", 0)
                    
                    return AIMessage(content=content, additional_kwargs=additional_kwargs)
                    
            except (httpx.ReadError, httpx.ConnectError, httpx.TimeoutException, 
                    httpx.RemoteProtocolError, ConnectionError, OSError) as e:
                last_error = e
                print(f"⚠️ 第{attempt}次尝试网络错误: {type(e).__name__} - {str(e)[:100]}")
                if attempt < self.max_retries:
                    wait_time = self.retry_delay * (2 ** (attempt - 1))  # 指数退避
                    print(f"   等待 {wait_time:.1f} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    print(f"❌ 已达到最大重试次数 ({self.max_retries}次)")
                    raise
            except Exception as e:
                # 其他异常不重试
                print(f"❌ API 调用异常: {type(e).__name__} - {str(e)}")
                raise
        
        # 如果所有重试都失败
        if last_error:
            raise last_error
        raise Exception("API 调用失败，未知错误")
    
    def stream(self, messages: List[BaseMessage]):
        """
        流式调用 API（简化实现，实际返回单个结果）
        如果需要真正的流式输出，需要更复杂的实现
        """
        # 简化实现：直接调用 invoke 并 yield 结果
        result = self.invoke(messages)
        yield result


# 便捷函数：创建原告律师专用的 LLM
def create_plaintiff_llm(
    model: str = "ym/deepseek/deepseek-v3.2",
    api_key: str = "sk-9eba1adb38fa4cb1af5dca05f58f8472",
    base_url: str = "https://openrouter.alibaba-inc.com/api/openapi/v1",
    temperature: float = 0.9,
    max_retries: int = 5,
    extra_headers: Optional[Dict[str, str]] = None
) -> CustomOpenRouterLLM:
    """
    创建原告律师专用的 LLM 客户端
    
    Args:
        model: 模型名称
        api_key: API Key
        base_url: API Base URL
        temperature: 温度参数
        max_retries: 最大重试次数
        extra_headers: 额外的请求头
    
    Returns:
        CustomOpenRouterLLM 实例
    """
    headers = extra_headers or {}
    # OpenRouter 可能需要 bizCode
    if "bizCode" not in headers:
        headers["bizCode"] = "default"
    
    return CustomOpenRouterLLM(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
        max_retries=max_retries,
        extra_headers=headers
    )


# 便捷函数：创建被告律师专用的 LLM
def create_defendant_llm(
    model: str = "ym/deepseek/deepseek-v3.2",
    api_key: str = "sk-9eba1adb38fa4cb1af5dca05f58f8472",
    base_url: str = "https://openrouter.alibaba-inc.com/api/openapi/v1",
    temperature: float = 0.9,
    max_retries: int = 5,
    extra_headers: Optional[Dict[str, str]] = None
) -> CustomOpenRouterLLM:
    """
    创建被告律师专用的 LLM 客户端
    
    Args:
        model: 模型名称
        api_key: API Key
        base_url: API Base URL
        temperature: 温度参数
        max_retries: 最大重试次数
        extra_headers: 额外的请求头
    
    Returns:
        CustomOpenRouterLLM 实例
    """
    headers = extra_headers or {}
    # OpenRouter 可能需要 bizCode
    if "bizCode" not in headers:
        headers["bizCode"] = "default"
    
    return CustomOpenRouterLLM(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
        max_retries=max_retries,
        extra_headers=headers
    )
