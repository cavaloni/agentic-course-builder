# Deployment Guide

This guide covers deploying the Agentic Course Builder to production using Docker and fly.io.

## Prerequisites

- Docker installed locally
- fly.io account (for fly.io deployment)
- Required API keys:
  - OpenAI API key or Anthropic API key
  - Serper API key or Brave Search API key

## Environment Variables

Before deploying, you need to configure the following environment variables. Copy `.env.example` to `.env` and fill in your values:

### Required Variables

#### LLM Provider (choose one)
- `LLM_PROVIDER`: Set to `openai` or `anthropic`
- `OPENAI_API_KEY`: Your OpenAI API key (if using OpenAI)
- `ANTHROPIC_API_KEY`: Your Anthropic API key (if using Anthropic)

#### Search Provider (choose one)
- `SEARCH_PROVIDER`: Set to `serper` or `brave`
- `SERPER_API_KEY`: Your Serper API key (if using Serper)
- `BRAVE_API_KEY`: Your Brave Search API key (if using Brave)

#### Fetch Provider
- `FETCH_PROVIDER`: Set to `httpx` for production

### Optional Variables

- `DATABASE_URL`: PostgreSQL connection string (for production persistence)
- `REDIS_URL`: Redis connection string (for enhanced checkpointer)
- `OUTPUT_DIR`: Directory for generated courses (default: `./output`)
- `PORT`: Application port (default: `8000`)
- `LOG_LEVEL`: Logging level (default: `INFO`)
- `ENVIRONMENT`: Environment name (development, staging, production)
- `SECRET_KEY`: Secret key for session management
- `RATE_LIMIT_PER_MINUTE`: Rate limit for API requests
- `ENABLE_LINK_VERIFICATION`: Enable link checking (default: `true`)
- `ENABLE_CURRICULUM_CHECKS`: Enable quality checks (default: `true`)
- `MAX_GENERATION_TIME`: Max time for course generation in seconds (default: `3600`)
- `CORS_ORIGINS`: Comma-separated list of allowed origins (default: localhost:3000,localhost:8080)

## Local Docker Deployment

### Build the Docker Image

```bash
make build
```

### Run with Docker Compose

Use the provided `docker-compose.yml` file:

```yaml
version: '3.8'

services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - LLM_PROVIDER=openai
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - SEARCH_PROVIDER=serper
      - SERPER_API_KEY=${SERPER_API_KEY}
      - FETCH_PROVIDER=httpx
    volumes:
      - ./output:/app/output
    restart: unless-stopped

  postgres:
    image: postgres:15
    environment:
      - POSTGRES_DB=course_builder
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    restart: unless-stopped

volumes:
  postgres_data:
```

Run with:

```bash
make run
```

Or manually:

```bash
docker-compose up -d
```

### Run with Docker Directly

```bash
docker run -d \
  --name course-builder \
  -p 8000:8000 \
  -e LLM_PROVIDER=openai \
  -e OPENAI_API_KEY=your-key-here \
  -e SEARCH_PROVIDER=serper \
  -e SERPER_API_KEY=your-key-here \
  -e FETCH_PROVIDER=httpx \
  -v $(pwd)/output:/app/output \
  agentic-course-builder
```

## fly.io Deployment

### 1. Install flyctl

```bash
curl -L https://fly.io/install.sh | sh
```

### 2. Authenticate

```bash
flyctl auth login
```

### 3. Set Environment Variables

```bash
flyctl secrets set OPENAI_API_KEY=your-key-here
flyctl secrets set SERPER_API_KEY=your-key-here
flyctl secrets set LLM_PROVIDER=openai
flyctl secrets set SEARCH_PROVIDER=serper
flyctl secrets set FETCH_PROVIDER=httpx
flyctl secrets set CORS_ORIGINS=https://your-gateway-domain.com
```

### 4. Deploy

```bash
flyctl launch
```

Or if `fly.toml` already exists:

```bash
flyctl deploy
```

### 5. Add Database (Optional)

```bash
flyctl postgres create
```

Update `DATABASE_URL` in secrets:

```bash
flyctl secrets set DATABASE_URL=postgresql://...
```

### 6. Add Redis (Optional)

```bash
flyctl redis create
```

Update `REDIS_URL` in secrets:

```bash
flyctl secrets set REDIS_URL=redis://...
```

### 7. Scale the Application

**Note**: The application uses in-memory run state tracking, so scaling to multiple machines requires Redis for state sharing:

```bash
# Add Redis for state sharing
flyctl redis create
flyctl secrets set REDIS_URL=redis://...

# Then scale to multiple machines
flyctl scale count 2

# Set memory and CPU
flyctl scale vm shared-cpu-1x --memory 512
```

### 8. View Logs

```bash
flyctl logs
```

### 9. Open the Application

```bash
flyctl open
```

## Health Checks

The application includes a health check endpoint at `/health`:

```bash
curl https://your-app.fly.dev/health
```

Expected response:

```json
{
  "status": "healthy"
}
```

## API Endpoints

Once deployed, the API will be available at:

- Base URL: `https://your-app.fly.dev`
- API v1: `https://your-app.fly.dev/api/v1`
- Interactive docs: `https://your-app.fly.dev/docs`
- ReDoc: `https://your-app.fly.dev/redoc`

### Build Course Endpoint

**Synchronous** (for testing):
```bash
POST /api/v1/build
Content-Type: application/json

{
  "course_request": {
    "topic": "Python programming for beginners",
    "target_audience": "beginner",
    "goals": ["Write Python scripts", "Use basic data structures"],
    "constraints": {
      "total_duration_weeks": 8,
      "hours_per_week": 5
    },
    "tone_preference": "friendly and practical"
  }
}
```

**Streaming** (recommended for production):
```bash
POST /api/v1/build/stream
Content-Type: application/json

{...same request body...}
```

Returns Server-Sent Events with real-time progress.

**Run Management**:
```bash
POST /api/v1/runs          # Create new run (background)
GET  /api/v1/runs/{id}    # Get run status
GET  /api/v1/runs/{id}/stream  # Stream run events
DELETE /api/v1/runs/{id}  # Cancel run
```

## Monitoring

### fly.io Metrics

View metrics in the fly.io dashboard or using flyctl:

```bash
flyctl dashboard
```

### Application Logs

```bash
# Live logs
flyctl logs

# Follow logs
flyctl logs -a app-name

# Specific number of lines
flyctl logs --lines 100
```

## Troubleshooting

### Container Won't Start

Check health check logs:

```bash
flyctl logs -a app-name
```

### Database Connection Issues

Verify database is running:

```bash
flyctl postgres list
```

Check connection string:

```bash
flyctl secrets list
```

### Out of Memory Errors

Scale up resources:

```bash
flyctl scale vm shared-cpu-2x --memory 1024
```

### Slow Performance

1. Check resource usage:
   ```bash
   flyctl status
   ```

2. Scale horizontally:
   ```bash
   flyctl scale count 3
   ```

3. Enable Redis for caching:
   ```bash
   flyctl redis create
   flyctl secrets set REDIS_URL=...
   ```

## Security Best Practices

1. **Never commit API keys** to version control
2. **Use strong secret keys** in production
3. **Restrict CORS origins** in production via `CORS_ORIGINS` environment variable
4. **Enable rate limiting** to prevent abuse
5. **Use HTTPS** only (enabled by default on fly.io)
6. **Rotate secrets regularly**
7. **Monitor logs** for suspicious activity
8. **Use Redis for state sharing** if scaling beyond 1 machine

## Backup and Recovery

### Database Backup

```bash
flyctl postgres create -c my-db-backup --snapshot-id latest
```

### Export Data

```bash
flyctl pg_dump -a app-name > backup.sql
```

### Import Data

```bash
flyctl pg-deploy -a app-name --local-file backup.sql
```

## Cost Optimization

1. Use `auto_stop_machines = true` in `fly.toml` (enabled by default)
2. Scale to zero when not in use
3. Use appropriate VM sizes (512MB minimum)
4. Monitor and optimize resource usage
5. Use single worker unless you need Redis for state sharing

## Updating the Application

### Push Changes

```bash
git add .
git commit -m "Update application"
git push
```

### Deploy

```bash
make deploy
```

Or manually:

```bash
flyctl deploy
```

### Rollback

```bash
flyctl deploy --rollback
```

## Support

For issues or questions:
- Check the logs: `flyctl logs`
- Review health checks: `flyctl status`
- Consult fly.io docs: https://fly.io/docs/
