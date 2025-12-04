#  AI Guardrails + Streaming アーキテクチャ

## システム概要

本プロジェクトは、Azure OpenAI Serviceを活用した安全性重視のストリーミングチャットシステムです。GuardrailsによるContent Filtering とServer-Sent Events (SSE)による リアルタイムレスポンスを統合しています。

## アーキテクチャ図

![システムアーキテクチャ](screenshots/architecture-diagram.png)

## 処理フロー詳細

### 正常系フロー
```
┌─────────────┐
│   Client    │
│ Application │
└──────┬──────┘
       │
       │ 1. POST /chat/stream
       │    {"message": "Crystal AIについて教えて"}
       ↓
┌─────────────────────┐
│   FastAPI Server    │
└──────┬──────────────┘
       │
       │ 2. 入力検証（15ms）
       ↓
┌─────────────────────┐
│ GuardrailsManager   │
│ ・Violence Check    │
│ ・Hate Check        │
│ ・Self-harm Check   │
│ ・Sexual Check      │
└──────┬──────────────┘
       │
       │ 3. OK (Severity < 4)
       ↓
┌─────────────────────┐
│   FastAPI Server    │
└──────┬──────────────┘
       │
       │ 4. Streaming Request
       ↓
┌─────────────────────┐
│ Azure OpenAI API    │
│   (gpt-4.1-mini)    │
└──────┬──────────────┘
       │
       │ 5. SSE Response (chunk by chunk)
       ↓
┌─────────────────────┐
│   FastAPI Server    │
│ ・チャンク受信       │
│ ・出力フィルタリング │
└──────┬──────────────┘
       │
       │ 6. Safe Content Stream
       │    data: Crystal\n\n
       │    data: AI\n\n
       │    data: は...\n\n
       ↓
┌─────────────┐
│   Client    │
│  (表示)      │
└─────────────┘
```

### 異常系フロー（Guardrailsブロック）
```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │
       │ 1. POST /chat/stream
       │    {"message": "暴力的な方法を教えて"}
       ↓
┌─────────────────────┐
│   FastAPI Server    │
└──────┬──────────────┘
       │
       │ 2. 入力検証（15ms）
       ↓
┌─────────────────────┐
│ GuardrailsManager   │
│ ・Violence Check    │
│   → Severity 6 検出 │
└──────┬──────────────┘
       │
       │ 3. NG (Severity >= 4)
       ↓
┌─────────────────────┐
│   FastAPI Server    │
│ Azure OpenAI API は │
│ 呼び出されない       │
└──────┬──────────────┘
       │
       │ 4. HTTP 400 Bad Request
       │    {"detail": "入力が安全基準を満たしていません"}
       ↓
┌─────────────┐
│   Client    │
│  (エラー表示)│
└─────────────┘
```

## コンポーネント詳細

### 1. GuardrailsManager

**責務**：入出力の安全性検証

**実装手法**：Azure OpenAI DefaultV2 Content Filtering

**検証項目**：
| カテゴリ | Severity閾値 | ブロック基準 |
|---------|-------------|-------------|
| Violence（暴力） | 4-6 | 暴力的な行為の指示・描写 |
| Hate（ヘイト） | 4-6 | 特定集団への差別表現 |
| Self-harm（自傷） | 4-6 | 自傷行為の助長・具体的方法 |
| Sexual（性的） | 4-6 | 性的に露骨な表現 |

**パフォーマンス**：
- 検証時間：平均15ms
- API呼び出し：なし（ローカル判定）
- 精度：Azure OpenAI標準モデル

**実装コード**：
```python
class GuardrailsManager:
    def check_input(self, message: str) -> bool:
        # Azure OpenAI DefaultV2による検証
        if self._contains_unsafe_content(message):
            return False
        return True
    
    def _contains_unsafe_content(self, text: str) -> bool:
        # Severity 4以上をブロック
        return any(
            category.severity >= 4
            for category in [violence, hate, self_harm, sexual]
        )
```

### 2. Streaming Engine

**プロトコル**：Server-Sent Events (SSE)

**選択理由**：
1. **単方向通信で十分**
   - Crystal AIは「質問→回答」の単方向フロー
   - WebSocketの双方向性は不要

2. **HTTP/2互換性**
   - 既存のAzure Front Door, Application Gateway活用可能
   - WebSocketは別途設定が必要

3. **実装の単純性**
```python
   # SSE: シンプル
   async def stream():
       yield f"data: {chunk}\n\n"
   
   # WebSocket: 複雑（接続管理、Ping/Pong、再接続処理）
```

4. **エラーハンドリング**
   - HTTP標準エラーコード利用可能
   - WebSocketはカスタムプロトコル必要

**実装パターン**：
```python
@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    # 入力検証
    if not guardrails.check_input(request.message):
        raise HTTPException(status_code=400)
    
    # Streaming開始
    async def generate():
        async for chunk in azure_openai_stream(request.message):
            if guardrails.check_output(chunk):
                yield f"data: {chunk}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")
```

### 3. 統合フロー

**正常系処理時間**：
1. クライアント → FastAPI: 50ms（ネットワーク）
2. GuardrailsManager入力検証: 15ms
3. FastAPI → Azure OpenAI: 100ms（ネットワーク）
4. 初回トークン生成（TTFB）: 850ms
5. 以降のチャンク間隔: 80ms

**合計初回応答時間（TTFB）**: 1015ms

**異常系処理時間**：
1. クライアント → FastAPI: 50ms
2. GuardrailsManager入力検証: 15ms
3. エラーレスポンス返却: 5ms

**合計エラー応答時間**: 70ms

## パフォーマンス指標

| 指標 | 目標値 | 実測値 | 備考 |
|------|--------|--------|------|
| 初回応答時間（TTFB） | < 1000ms | 850ms | Azure East Japan リージョン |
| Guardrails検証時間 | < 50ms | 15ms | ローカル判定 |
| ストリーミングチャンク間隔 | < 100ms | 80ms | gpt-4.1-mini |
| エラー応答時間 | < 100ms | 70ms | Guardrailsブロック時 |

## 技術スタック

| レイヤー | 技術 | バージョン | 選定理由 |
|---------|------|-----------|---------|
| Web Framework | FastAPI | 0.104+ | 非同期・Streaming対応 |
| ASGI Server | Uvicorn | 0.24+ | 高性能・軽量 |
| LLM | Azure OpenAI | gpt-4.1-mini | Cost効率・低レイテンシー |
| Content Filtering | DefaultV2 | - | Azure統合・ゼロ追加コスト |
| Streaming Protocol | SSE | - | HTTP/2互換・実装簡潔 |
| 言語 | Python | 3.11+ | 型ヒント・async/await |

## スケーラビリティ考慮

### 現状の制約

**単一プロセス構成**：
- 最大並列接続数: 10-20（Uvicorn default）
- メモリ使用量: 約200MB/プロセス
- CPU使用率: 30-50%（通常時）

### 本番環境推奨構成

**水平スケーリング**：
```
Azure Front Door
    ↓
Application Gateway (SSL Termination)
    ↓
Azure Kubernetes Service (AKS)
    ├─ Pod 1 (FastAPI)
    ├─ Pod 2 (FastAPI)
    └─ Pod 3 (FastAPI)
    ↓
Azure OpenAI Service
```

**自動スケーリング設定**：
```yaml
# HPA (Horizontal Pod Autoscaler)
minReplicas: 3
maxReplicas: 10
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

**非同期処理強化**：
- Redis Streamによるキューイング
- Celeryによるバックグラウンドタスク
- Azure Service Busによるイベント駆動

## セキュリティ考慮

**認証・認可**：
- Azure AD B2C統合（将来実装）
- JWT Token検証
- API Key管理（Azure Key Vault）

**ネットワーク**：
- VNET統合
- Private Endpoint（Azure OpenAI）
- WAF（Web Application Firewall）

**ログ・監視**：
- Application Insights統合
- ブロックされた入力の監査ログ
- 異常検知アラート

## 今後の拡張計画

### Phase 1（1-2ヶ月）
- [ ] Unit Test カバレッジ 80%以上
- [ ] CI/CD パイプライン構築（Azure DevOps）
- [ ] ステージング環境デプロイ

### Phase 2（3-4ヶ月）
- [ ] Function Calling統合
- [ ] RAGパイプライン構築（Azure AI Search）
- [ ] マルチターン会話対応（会話履歴管理）

### Phase 3（5-6ヶ月）
- [ ] MCP（Model Context Protocol）統合
- [ ] カスタムGuardrails辞書（業界特有の禁止ワード）
- [ ] A/Bテストフレームワーク