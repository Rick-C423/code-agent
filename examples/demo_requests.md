# Demo Requests

Start the API:

```bash
uvicorn app.main:app --reload
```

Analyze a local repository:

```bash
curl -X POST http://127.0.0.1:8000/repo/analyze ^
  -H "Content-Type: application/json" ^
  -d "{\"local_path\":\"C:\\code\\some-project\"}"
```

Analyze a GitHub repository:

```bash
curl -X POST http://127.0.0.1:8000/repo/analyze ^
  -H "Content-Type: application/json" ^
  -d "{\"repo_url\":\"https://github.com/tiangolo/fastapi\"}"
```

Ask a question:

```bash
curl -X POST http://127.0.0.1:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"repo_id\":\"<repo_id>\",\"question\":\"这个项目怎么启动？\"}"
```

Generate a report:

```bash
curl -X POST http://127.0.0.1:8000/report/generate ^
  -H "Content-Type: application/json" ^
  -d "{\"repo_id\":\"<repo_id>\"}"
```
