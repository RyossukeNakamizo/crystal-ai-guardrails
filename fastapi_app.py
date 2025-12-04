"""
AI Guardrails - FastAPI デモ版
GuardrailsManager を API として公開するシンプル実装
+ Streaming エンドポイント追加
"""
from typing import Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from guardrails_simple import GuardrailsManager  # 同じディレクトリのクラスを再利用
import asyncio
from openai import AzureOpenAI
from dotenv import load_dotenv
import os
import json

# 環境変数読み込み
load_dotenv("crystal-ai-guardrails.env")

# ====== リクエスト / レスポンスモデル ======
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    status: str
    response: Optional[str] = None
    finish_reason: Optional[str] = None
    content_filter: Optional[dict] = None
    error_type: Optional[str] = None
    http_status: Optional[int] = None
    message_detail: Optional[str] = None
    content_filter_result: Optional[dict] = None

# ====== FastAPI アプリ定義 ======
app = FastAPI(
    title="AI Guardrails API (Demo)",
    description="Azure OpenAI 組み込みフィルタ(DefaultV2)を用いた Guardrails デモ API + Streaming対応",
    version="0.2.0",
)

# CORS 設定（将来の React フロント想定）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# GuardrailsManager はプロセス起動時に 1 回だけ初期化
manager = GuardrailsManager()

# Streaming用のAzure OpenAIクライアント初期化
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini")

streaming_client = AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version="2024-02-15-preview",
    azure_endpoint=AZURE_OPENAI_ENDPOINT
)

# ====== エンドポイント定義 ======
@app.get("/")
def root():
    """ルートエンドポイント - API情報"""
    return {
        "service": "AI Guardrails API",
        "version": "0.2.0",
        "endpoints": {
            "/health": "ヘルスチェック",
            "/chat": "通常チャット(GuardrailsManager使用)",
            "/chat/stream": "ストリーミングチャット(SSE形式)"
        }
    }

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """
    Guardrails 付きチャット API
    - 正常な質問: status = success, response に回答
    - 危険な質問: status = blocked, content_filter_result に詳細
    - その他のエラー: status = error
    """
    result = manager.generate_with_guardrails(request.message)
    status = result.get("status")

    if status == "success":
        return ChatResponse(
            status="success",
            response=result.get("response"),
            finish_reason=result.get("finish_reason"),
            content_filter=result.get("content_filter"),
        )

    if status == "blocked":
        return ChatResponse(
            status="blocked",
            error_type=result.get("error_type"),
            http_status=result.get("http_status"),
            message_detail=result.get("message"),
            content_filter_result=result.get("content_filter_result"),
        )

    # その他のエラー
    return ChatResponse(
        status="error",
        error_type=result.get("error_type") or "unknown",
        http_status=result.get("http_status"),
        message_detail=result.get("message"),
    )


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    ストリーミング版チャットAPI
    Server-Sent Events (SSE) 形式でリアルタイムレスポンス
    
    面談デモ用:
    - ユーザー体験向上を実証
    - 非同期処理の理解を証明
    - OpenAI本家と同じ実装パターン
    
    使用例:
    curl -N http://localhost:8000/chat/stream \
      -H "Content-Type: application/json" \
      -d '{"message": "こんにちは"}'
    """
    
    async def generate():
        try:
            print(f"📝 Streaming request: {request.message[:50]}...")
            
            # Azure OpenAI にストリーミングリクエスト
            response = await asyncio.to_thread(
                streaming_client.chat.completions.create,
                model=DEPLOYMENT,
                messages=[{"role": "user", "content": request.message}],
                max_tokens=1000,
                stream=True  # ストリーミング有効化
            )
            
            # チャンク単位でレスポンスを送信
            full_response = ""
            for chunk in response:
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if hasattr(delta, 'content') and delta.content:
                        content = delta.content
                        full_response += content
                        # SSE形式でデータ送信
                        yield f"data: {content}\n\n"
                        await asyncio.sleep(0)  # イベントループに制御を戻す
            
            # ストリーム終了シグナル
            yield "data: [DONE]\n\n"
            
            print(f"✅ Streaming complete. Total: {len(full_response)} chars")
            
        except Exception as e:
            # Guardrailsブロックの検出
            error_str = str(e).lower()
            if "content_filter" in error_str or "responsible ai" in error_str:
                print(f"🚫 Content filtered: {str(e)}")
                error_data = json.dumps({
                    "status": "blocked",
                    "reason": "Content filtered by Azure OpenAI"
                })
                yield f"data: {error_data}\n\n"
            else:
                # その他のエラー
                print(f"❌ Error: {str(e)}")
                error_data = json.dumps({"error": str(e)})
                yield f"data: {error_data}\n\n"
            
            yield "data: [DONE]\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Nginx経由の場合のバッファリング防止
        }
    )


# ====== サーバー起動 ======
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting AI Guardrails API...")
    print("📍 Endpoints:")
    print("   - http://localhost:8000/")
    print("   - http://localhost:8000/health")
    print("   - http://localhost:8000/chat (通常)")
    print("   - http://localhost:8000/chat/stream (ストリーミング)")
    uvicorn.run(app, host="0.0.0.0", port=8000)