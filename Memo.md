1.	スクリーンショット取得
	•	テスト1の「success + content_filter = none」
	•	テスト2の「blocked + HTTP 400 + content_filter_result」
	•	それぞれターミナルの全体が映るように撮っておく。
	2.	README.md に書いておくべき内容
	•	実行方法（venv, python3 guardrails_simple.py）
	•	正常ケース / ブロックケースの説明（上の3ポイントを要約して記載）
	•	個人アカウント制約 → 「まず組み込みフィルタで MVP、その後 Content Safety を追加できる設計」というストーリー。
	3.	面接用メモ
	•	「なぜ組み込みフィルタのみから始めたか」
	•	「Content Safety API を足すとどう拡張するか（3層 Guardrails）」
	•	「ログに何を残して、どうモニタリング・トレーサビリティを担保するか」