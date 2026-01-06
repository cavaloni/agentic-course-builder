# Deployment Documentation

This directory contains comprehensive deployment documentation for the Agentic Course Builder.

## Documentation Files

### [QUICK_START.md](./QUICK_START.md)
**Start here!** A quick reference guide to get you deployed in minutes.

Covers:
- Local Docker deployment
- fly.io cloud deployment
- Required environment variables
- Common issues and solutions

### [DEPLOYMENT.md](./DEPLOYMENT.md)
Comprehensive deployment guide with detailed instructions.

Covers:
- Prerequisites and setup
- Environment variable configuration
- Local Docker deployment
- fly.io deployment steps
- Database setup (PostgreSQL, Redis)
- Health checks and monitoring
- Troubleshooting
- Security best practices
- Backup and recovery
- Cost optimization

### [API_REFERENCE.md](./API_REFERENCE.md)
Complete API reference documentation.

Covers:
- All endpoints (synchronous, streaming, run management)
- Request/response schemas
- Server-Sent Events format
- Error handling
- Data models
- Interactive documentation links

## Quick Reference

### Local Development
```bash
make setup    # Copy .env.example to .env
make build    # Build Docker image
make run      # Start with Docker Compose
make health   # Check health status
make stop     # Stop services
make logs     # View logs
```

### fly.io Deployment
```bash
make deploy      # Deploy to fly.io
make fly-open    # Open in browser
make fly-logs    # View logs
make fly-status  # Check status
make fly-secrets # List secrets
```

### Environment Variables

Required for production:
- `LLM_PROVIDER` + `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`
- `SEARCH_PROVIDER` + `SERPER_API_KEY` or `BRAVE_API_KEY`
- `FETCH_PROVIDER=httpx`
- `CORS_ORIGINS` (comma-separated list of allowed origins)

See `.env.example` for all available variables.

## Architecture Notes

- **Single Worker**: Uses 1 worker due to in-memory run state tracking
- **Streaming API**: Supports Server-Sent Events for real-time progress
- **Health Check**: Uses `/health` endpoint with curl-based check
- **CORS**: Configurable via `CORS_ORIGINS` environment variable

## Deployment Targets

### Docker
- **File**: `Dockerfile`
- **Compose**: `docker-compose.yml`
- **Port**: 8000
- **Health Check**: `/health`

### fly.io
- **File**: `fly.toml`
- **Port**: 8000
- **Health Check**: `/health` (curl-based)
- **Workers**: 1 (single process for in-memory state)
- **Auto-stop**: Enabled by default
- **HTTPS**: Forced by default
- **Region**: sjc (configurable)

## Support

For detailed information:
1. Start with [QUICK_START.md](./QUICK_START.md)
2. Refer to [DEPLOYMENT.md](./DEPLOYMENT.md) for detailed guidance
3. Check [API_REFERENCE.md](./API_REFERENCE.md) for endpoint documentation
4. Check [fly.io documentation](https://fly.io/docs/)
5. Review [Docker documentation](https://docs.docker.com/)

## Architecture

```
┌─────────────────┐
│   Load Balancer │ (fly.io)
└────────┬────────┘
         │
┌────────▼────────┐
│  FastAPI App    │ (Port 8000)
│  /health        │
│  /api/v1/*      │
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
┌───▼───┐ ┌──▼────┐
│ Redis │ │Postgres│
│:6379  │ │ :5432  │
└───────┘ └────────┘
```

## Next Steps

1. Copy `.env.example` to `.env`
2. Add your API keys
3. Run `make setup` (if needed)
4. Deploy locally: `make run`
5. Or deploy to fly.io: `make deploy`

For questions or issues, refer to the main project README or create an issue in the repository.
