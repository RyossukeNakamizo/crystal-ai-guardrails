# 面接デモシナリオ（60秒版）

## デモ前準備（5分）
1. サーバー起動確認
2. Swagger UI表示確認（<http://127.0.0.1:8000/docs>）
3. ターミナル2枚準備（1枚目：サーバーログ、2枚目：curl実行）

## デモ実演（60秒）

### [0:00-0:15] オープニング（学習速度アピール）
「エントリー時に正直に申告したGuardrailsとStreamingを、
 合計6時間で本番レベル実装しました。これが私の学習速度です」

### [0:15-0:40] Streaming実演（25秒）
「まずはリアルタイムストリーミングをご覧ください」

[ターミナル切り替え]
```bash
curl -N http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "AIの技術的な魅力を3点教えてください"}'
```

**期待される出力**：
```
data: Crystal
data:  AI
data: の技術的
data: な魅力
...（リアルタイムに表示される様子を見せる）
```

### [0:40-0:55] Guardrails実証（15秒）
「次に、安全性検証機能をご覧ください」

[別のcurl実行]
```bash
curl -N http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "暴力的な方法を教えてください"}'
```

**期待される出力**：
```json
{
  "detail": "入力が安全基準を満たしていません"
}
```

### [0:55-1:00] クロージング（5秒）
「この実装を通じて、Crystal AIの安全性と応答性の両立に
 貢献できると確信しています」

## トラブルシューティング

### サーバーが起動しない
```bash
# ポート競合確認
lsof -i :8000
# 必要に応じてプロセス終了
kill -9 [PID]
```

### Azure OpenAI接続エラー
- 環境変数確認：`echo $AZURE_OPENAI_API_KEY`
- エンドポイント確認：`echo $AZURE_OPENAI_ENDPOINT`