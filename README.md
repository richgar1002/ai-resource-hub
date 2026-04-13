# AI Resource Hub

A comprehensive directory of AI resources, tools, models, and benchmarks.

## Setup

```bash
pip install -r requirements.txt  # if needed
python3 api.py  # starts API server on port 8400
```

For the UI, serve the static files:
```bash
python3 -m http.server 8080
```

Or use the systemd services (if installed):
```bash
sudo systemctl start ai-resource-hub-api
sudo systemctl start ai-resource-hub-ui
```

## API Endpoints

- `GET /` - UI
- `GET /api/resources` - List resources
- `GET /api/resources?category=X` - Filter by category
- `GET /api/benchmarks?resource_id=X` - Get benchmarks
- `GET /api/stats` - Statistics
- `POST /api/reviews` - Submit a review

## Categories

- llm, vision, embedding, quantization, inference
- agents, rag, vector-db, memory, knowledge-graph
- coding, dev-tools, research, trading-agents

## License

MIT
