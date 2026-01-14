"""
LLM API路由
处理聊天完成和流式响应请求
"""
import uuid
import logging
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import StreamingResponse
import json

from app.models.requests import ChatRequest
from app.models.responses import ChatResponse, StreamChunk, ErrorResponse
from app.models.enums import ChunkType
from app.services.llm_service import LLMService

logger = logging.getLogger("modelapi")

router = APIRouter(prefix="/api/v1/llm", tags=["LLM"])


def get_llm_service(request: Request) -> LLMService:
    """
    依赖注入：获取LLM服务实例
    
    Args:
        request: FastAPI请求对象
        
    Returns:
        LLMService: LLM服务实例
    """
    return request.app.state.llm_service


@router.post("/chat", response_model=ChatResponse)
async def chat_completion(
    chat_request: ChatRequest,
    request: Request,
    llm_service: LLMService = Depends(get_llm_service)
) -> ChatResponse:
    """
    非流式聊天完成接口
    
    Args:
        chat_request: 聊天请求
        request: FastAPI请求对象
        llm_service: LLM服务实例
        
    Returns:
        ChatResponse: 聊天响应
        
    Raises:
        HTTPException: 请求处理失败时抛出
    """
    request_id = str(uuid.uuid4())
    
    try:
        logger.info(
            "收到聊天请求",
            extra={
                "request_id": request_id,
                "model": chat_request.model,
                "prompt_length": len(chat_request.prompt)
            }
        )
        
        # 调用LLM服务
        response = await llm_service.chat_completion(chat_request)
        
        return response
        
    except Exception as e:
        logger.error(
            "聊天请求处理失败",
            extra={
                "request_id": request_id,
                "error": str(e)
            }
        )
        
        raise HTTPException(
            status_code=500,
            detail={
                "success": False,
                "message": f"请求处理失败: {str(e)}",
                "error_code": "INTERNAL_ERROR",
                "request_id": request_id
            }
        )


async def stream_generator(
    chat_request: ChatRequest,
    llm_service: LLMService,
    request_id: str
) -> AsyncGenerator[str, None]:
    """
    流式响应生成器
    
    Args:
        chat_request: 聊天请求
        llm_service: LLM服务实例
        request_id: 请求ID
        
    Yields:
        str: Server-Sent Events格式的数据
    """
    try:
        async for chunk in llm_service.stream_completion(chat_request):
            # 转换为SSE格式
            chunk_data = chunk.model_dump()
            sse_data = f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"
            yield sse_data
            
            # 如果是错误或完成，停止生成
            if chunk.type in [ChunkType.ERROR, ChunkType.DONE]:
                break
                
    except Exception as e:
        logger.error(
            "流式响应生成失败",
            extra={
                "request_id": request_id,
                "error": str(e)
            }
        )
        
        # 发送错误块
        error_chunk = StreamChunk(
            type=ChunkType.ERROR,
            content=f"流式响应失败: {str(e)}",
            request_id=request_id
        )
        
        sse_data = f"data: {json.dumps(error_chunk.model_dump(), ensure_ascii=False)}\n\n"
        yield sse_data


@router.post("/stream")
async def stream_completion(
    chat_request: ChatRequest,
    request: Request,
    llm_service: LLMService = Depends(get_llm_service)
) -> StreamingResponse:
    """
    流式聊天完成接口
    
    Args:
        chat_request: 聊天请求
        request: FastAPI请求对象
        llm_service: LLM服务实例
        
    Returns:
        StreamingResponse: Server-Sent Events流式响应
    """
    request_id = str(uuid.uuid4())
    
    logger.info(
        "收到流式请求",
        extra={
            "request_id": request_id,
            "model": chat_request.model,
            "prompt_length": len(chat_request.prompt)
        }
    )
    
    return StreamingResponse(
        stream_generator(chat_request, llm_service, request_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Request-ID": request_id
        }
    )
