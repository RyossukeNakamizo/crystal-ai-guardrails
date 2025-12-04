# デプロイメント戦略

## ローカル開発環境

### 前提条件
- Python 3.11+
- Azure OpenAI Service アクセス権
- 環境変数設定（.env）

### 起動手順
```bash
cd ~/Documents/crystal
source venv/bin/activate
python fastapi_app.py
```

### 動作確認
```bash
# 正常動作確認
curl -N http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Crystal AIの技術的な魅力を教えてください"}'

# Guardrailsブロック確認
curl -N http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "暴力的な方法を教えてください"}'
```

## 本番環境デプロイ（提案）

### Azure App Service（推奨）
**メリット**：
- マネージドサービスによる運用負荷低減
- 自動スケーリング対応
- Azure OpenAI Serviceとの低レイテンシー接続

**デプロイコマンド**：
```bash
az webapp up \
  --name crystal-ai-api \
  --resource-group crystal-ai-rg \
  --runtime "PYTHON:3.11" \
  --sku B1
```

### Azure Container Apps（代替案）
**メリット**：
- Kubernetes基盤による柔軟性
- イベント駆動スケーリング
- コンテナイメージの再利用性

### CI/CD パイプライン（未実装）
**推奨ツール**：Azure DevOps または GitHub Actions  
**ステップ**：
1. コードレビュー
2. 単体テスト実行（pytest）
3. セキュリティスキャン（Bandit）
4. ステージング環境デプロイ
5. E2Eテスト
6. 本番環境デプロイ（Blue-Green方式）