curl -X POST -N http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Crystal AIの技術的な魅力を3点教えてください"}'
```

## 期待される結果

Azure OpenAI (gpt-4.1-mini) からストリーミングレスポンスが返されます：
```
data: Crystal
data:  AI
data: の
data: 技術的
data: な
data: 魅力
...
data: [DONE]