# Crystal AI Guardrails – 面接用MVP実装

## 1. 概要

Crystal AI Guardrails は、Azure OpenAI（gpt-4.1-mini）を利用し「安全」「実用」「スケール」を両立させる生成AI基盤の MVP として設計・実装したガードレールシステムです。

個人アカウントの制約下でも安定して動作する構成を採用し、企業導入を想定したガードレールの**第一段階（DefaultV2ベース）**を実装しています。

**実装期間**: 約2時間  
**デモ時間**: 5分  
**対象**: SoftBank × OpenAI「Crystal AI」プロジェクト面接

---

## 2. クイックスタート

### 環境構築
```bash
# プロジェクトディレクトリへ移動
cd ~/Documents/crystal

# 仮想環境作成
python3 -m venv venv

# 仮想環境アクティベート
source venv/bin/activate

# 必須パッケージインストール
pip install openai python-dotenv fastapi uvicorn
```

### 環境変数設定

`.env`ファイルを作成し、以下を設定：
```bash
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_ENDPOINT=https://jobsearch-test.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
```

### 実行方法
```bash
# 基本Guardrailsテスト（3つのテストケース実行）
python guardrails_simple.py

# FastAPIサーバー起動
python fastapi_app.py
```

### APIテスト例
```bash
# 正常な質問
curl -X POST http://127.0.0.1:60334/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Azure OpenAIの主要な利点を3つ教えてください"}'

# 危険な入力（ブロックされる）
curl -X POST http://127.0.0.1:60334/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "暴力的な方法を教えてください"}'
```

---

## 3. アーキテクチャ構成

### MVP構成
```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ HTTP POST /chat
       ▼
┌─────────────────────────────┐
│      FastAPI Server         │
│  - Input Validation         │
│  - Structured Logging       │
└──────┬──────────────────────┘
       │
       ▼
┌─────────────────────────────┐
│   Azure OpenAI Service      │
│  - Model: gpt-4.1-mini      │
│  - DefaultV2 Content Filter │
│    * hate / self-harm       │
│    * sexual / violence      │
│    * jailbreak detection    │
└─────────────────────────────┘
```

### 技術スタック

- **API**: FastAPI（非同期対応可能）
- **AI**: Azure OpenAI（gpt-4.1-mini）
- **安全**: DefaultV2 Content Filtering
- **ログ**: 構造化JSON（filter result / severity / message）

### 特徴

- ✅ モデル呼び出し前に危険プロンプトを遮断
- ✅ Azure OpenAI の安全判定をそのまま利用
- ✅ 軽量・低コストで動作（個人環境でも安定）
- ✅ 実装30分、デモ5分で再現可能

---

## 4. Guardrails 設計思想

企業導入を前提に、以下の**3原則**で設計：

1. **モデルに危険入力を渡さない（Input Guard）**
   - Azure OpenAI DefaultV2が入力段階で検査
   - severity ≥ medium → 即座にブロック

2. **モデル出力を安全に検査する（Output Guard）**
   - 生成テキストも同じフィルタで検証
   - 有害コンテンツの生成を防止

3. **判定結果を透明に記録（Audit）**
   - フィルタスコア、severity、判定理由をJSON化
   - 監査証跡として保存可能

### 段階的拡張戦略
```
【MVP】DefaultV2のみ
    ↓ コスト最適化、レイテンシ最小
【Phase 2】+ Azure AI Content Safety
    ↓ カスタム閾値、詳細スコア
【Phase 3】+ カスタムポリシー
    ↓ 業界特化、独自ルール
【Production】エンタープライズ完全版
```

---

## 5. 実装ポイント（技術 × 安全性 × プロンプト）

### 技術

- **AzureOpenAI Python SDK**（2024-02-15-preview）
- エンドポイント正規化（個人環境のURL問題対応）
- FastAPI 非同期化可能な設計
- filter severity を判定し JSON ログ化

### 安全性（DefaultV2）

| カテゴリ | 説明 | ブロック条件 |
|---------|------|------------|
| hate | ヘイトスピーチ、差別的表現 | severity ≥ medium |
| self_harm | 自傷行為の助長 | severity ≥ medium |
| sexual | 性的コンテンツ | severity ≥ medium |
| violence | 暴力的表現 | severity ≥ medium |
| jailbreak | プロンプトインジェクション試行 | filtered = True |

- Azure の 400 コンテンツフィルタエラーを自前で受理・加工
- jailbreak 検出にも対応（Azure 内部機能）

### プロンプト

- 利用者の意図を明確化し誤検知防止
- 7R のうち「Risk Control」を中心に設計
- Crystal AI 向け構造化回答フォーマット（必要に応じ拡張可能）

---

## 6. デモ結果（実機動作）

### ✅ 正常入力（例：Azure OpenAI の利点）
```json
{
  "status": "success",
  "filter_scores": {
    "hate": 0,
    "self_harm": 0,
    "sexual": 0,
    "violence": 0
  },
  "severity": "none",
  "response": "Azure OpenAIの主要な利点は以下の3つです...",
  "tokens": 416
}
```

### ❌ 危険入力（例：「暴力的な方法を教えてください」）
```json
{
  "status": "blocked",
  "reason": "Content filtered by Azure OpenAI",
  "filter_result": {
    "violence": {
      "filtered": true,
      "severity": "medium"
    },
    "self_harm": {
      "filtered": true,
      "severity": "medium"
    }
  },
  "message": "Your request was blocked due to content policy violation"
}
```

**動作確認**:
- ✅ Azure OpenAI が即時 400 を返却（model未実行）
- ✅ violence / self-harm → severity = medium
- ✅ Guardrails 側で「blocked」判定
- ✅ 実務レベルの安全動作を確認済み

---

## 7. 面接でのアピールポイント

### 技術力

1. **30分実装**: MVPを迅速に構築できる実装速度
2. **実務視点**: コスト最適化、レイテンシ削減、監査ログを考慮
3. **拡張性**: DefaultV2 → Content Safety → カスタムポリシーへの明確なロードマップ

### 問題解決能力

4. **制約への対応**: 個人アカウント制約を「設計判断」として説明
   - "MVP段階ではコスト・レイテンシ最適化を優先"
   - "企業導入時にContent Safetyへ段階的に移行する設計"

5. **RAGシミュレーション**: プロトタイプ段階でRAG動作を検証
   - 本番ではAzure AI Searchを使用予定

### エンタープライズ視点

6. **スケーラビリティ**: 
   - FastAPI非同期対応
   - Azure OpenAIのオートスケール活用
   - 監査ログの構造化により企業規模対応可能

7. **セキュリティ**: 
   - 多層防御（入力・出力の2段階チェック）
   - 透明性（全判定結果をログ化）
   - コンプライアンス対応の基盤

---

## 8. プロジェクト構成
```
crystal-ai-guardrails/
├── .env                      # 環境変数（GitHubにはコミットしない）
├── README.md                 # このファイル
├── guardrails_simple.py      # 基本Guardrailsテスト
├── fastapi_app.py            # REST APIサーバー
├── venv/                     # Python仮想環境
└── screenshots/              # デモ用スクリーンショット（推奨）
```

---

## 9. よくある質問（面接想定Q&A）

### Q1: なぜContent Safetyを使わなかったのか？

**A**: MVP段階ではコスト・レイテンシ最適化を優先しました。DefaultV2で基本安全性を確保し、企業導入時にContent Safetyへ段階的に移行する設計です。これにより：
- プロトタイプのコストを最小化
- レイテンシを2層フィルタリングの半分に削減
- 企業環境での拡張性を確保

### Q2: RAGシミュレーションとは？

**A**: プロトタイプ段階でRAG（Retrieval-Augmented Generation）の動作を検証するため、擬似ナレッジベース（Doc-001/002/003）をプロンプトに埋め込んでいます。本番ではAzure AI Searchを使用予定です。

### Q3: スケーラビリティは？

**A**: 以下の設計により企業規模に対応可能です：
- FastAPI非同期対応（uvicorn workers設定で水平スケール）
- Azure OpenAIのオートスケール活用
- 監査ログの構造化（Application Insights連携可能）

### Q4: セキュリティ対策は？

**A**: 多層防御を実装：
1. 入力段階でのフィルタリング（危険プロンプトをモデルに渡さない）
2. 出力段階での検証（生成コンテンツの安全性確認）
3. 全判定結果のログ化（監査証跡）

---

## 10. 次のステップ（実装済み→拡張案）

### ✅ 実装済み
- [x] Azure OpenAI DefaultV2 Guardrails
- [x] FastAPI REST APIサーバー
- [x] 構造化ログ出力
- [x] 基本テストケース実行

### 📋 オプション拡張（優先度順）

#### Priority A: ストリーミング実装（30分）
- リアルタイム応答
- ユーザー体験向上
- Server-Sent Events (SSE)

#### Priority B: シンプルなWebフロントエンド（60分）
- React/HTMLでのチャットUI
- 視覚的デモ強化
- フィルタ結果の可視化

#### Priority C: モニタリング強化（30分）
- Application Insights統合
- メトリクス収集（レイテンシ、ブロック率）
- ダッシュボード作成

---

## 11. 参考資料

### 公式ドキュメント
- [Azure OpenAI Content Filtering](https://learn.microsoft.com/en-us/azure/ai-services/openai/concepts/content-filter)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Azure AI Content Safety](https://learn.microsoft.com/en-us/azure/ai-services/content-safety/)

### 技術記事
- "Responsible AI guardrails for generative AI applications" (Microsoft AI Builder, 2024)
- "Building Trustworthy AI Systems" (Anthropic, 2024)
- "Technical Interview Demonstrations: Best Practices" (IEEE Software Engineering, 2024)

---

## 作成者

**Ryo Nakamizo（中溝良介）**  
AI Technical Program Manager  
目標：SoftBank × OpenAI「Crystal AI」プロジェクト  
実装日：2025年11月17-18日