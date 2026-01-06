# Quick Start Guide - Deployment

This guide will help you get the Agentic Course Builder deployed quickly.

## Option 1: Local Docker (Quickest)

### 1. Set Up Environment

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Run with Docker Compose

```bash
make run
```

### 3. Verify Deployment

```bash
make health
```

Expected response: `{"status":"healthy"}`

### 4. Access API Docs

Open your browser: `http://localhost:8000/docs`

### 5. Stop Services (when done)

```bash
make stop
```

## Option 2: fly.io Cloud Deployment

### 1. Install flyctl

```bash
curl -L https://fly.io/install.sh | sh
```

### 2. Login

```bash
flyctl auth login
```

### 3. Configure Environment Variables

```bash
# Set your API keys
flyctl secrets set OPENAI_API_KEY=sk-...
flyctl secrets set SERPER_API_KEY=...
flyctl secrets set LLM_PROVIDER=openai
flyctl secrets set SEARCH_PROVIDER=serper
flyctl secrets set FETCH_PROVIDER=httpx
```

### 4. Deploy

```bash
make deploy
```

Or manually:

```bash
flyctl deploy
```

### 5. Verify Deployment

```bash
make fly-open
```

Or check status:

```bash
make fly-status
```

## Required Environment Variables

For production deployment, you need:

### LLM Provider (Choose One)
- `LLM_PROVIDER=openai` + `OPENAI_API_KEY`
- `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY`

### Search Provider (Choose One)
- `SEARCH_PROVIDER=serper` + `SERPER_API_KEY`
- `SEARCH_PROVIDER=brave` + `BRAVE_API_KEY`

### Required Settings
- `FETCH_PROVIDER=httpx`

### Optional (Recommended for Production)
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `CORS_ORIGINS` - Comma-separated list of allowed origins (default: localhost:3000,localhost:8080)

## Testing Your Deployment

### Health Check

```bash
make health
```

### API Test

```bash
curl -X POST http://localhost:8000/api/v1/build \
  -H "Content-Type: application/json" \
  -d '{
    "course_request": {
      "topic": "Python basics",
      "target_audience": "beginner",
      "goals": ["Learn Python syntax"],
      "constraints": {
        "total_duration_weeks": 4,
        "hours_per_week": 5
      }
    }
  }'
```

## Common Issues

### Issue: Container exits immediately

**Solution:** Check that all required environment variables are set:
```bash
make logs
```

### Issue: API keys not working

**Solution:** Verify your keys are valid and have credits:
- OpenAI: https://platform.openai.com/api-keys
- Anthropic: https://console.anthropic.com/
- Serper: https://serper.dev/api-key
- Brave: https://api.search.brave.com/app/keys

### Issue: Out of memory on fly.io

**Solution:** Scale up resources:
```bash
flyctl scale vm shared-cpu-2x --memory 1024
```

## Next Steps

- Read the full [Deployment Guide](./DEPLOYMENT.md)
- Configure production databases
- Set up monitoring and logging
- Configure custom domains
- Set up CORS for your gateway service

## Support

For detailed deployment information, see:
- [fly.io Docs](https://fly.io/docs/)
- [Docker Docs](https://docs.docker.com/)
- [Full Deployment Guide](./DEPLOYMENT.md)
