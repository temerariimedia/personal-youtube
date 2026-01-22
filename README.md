# PVSP - Personal Video Streaming Platform

A personal video streaming platform that replicates YouTube's core viewing experience.

## Features

- **Video Upload & Transcoding**: Upload videos that are automatically transcoded to HLS format (360p, 720p, 1080p)
- **Adaptive Streaming**: HLS playback with automatic quality selection
- **Search**: Full-text search across video titles and descriptions
- **Playlists**: Create and manage video playlists
- **Admin Dashboard**: Secure admin interface with JWT + TOTP MFA authentication
- **Cloud Storage**: AWS S3 for storage, CloudFront for CDN delivery

## Tech Stack

- **Frontend**: Next.js 15, React 19, Tailwind CSS 4, HLS.js
- **Backend**: FastAPI, SQLAlchemy 2 (async), Celery
- **Database**: PostgreSQL 16
- **Video Processing**: FFmpeg 6
- **Storage**: AWS S3 + CloudFront
- **Task Queue**: Celery + Redis

## Prerequisites

- Node.js 20+
- Python 3.11+
- pnpm 9+
- Docker & Docker Compose
- FFmpeg 6+ (for local development without Docker)
- AWS Account with S3 and CloudFront access

## Quick Start

### 1. Clone and Install

```bash
git clone <repository-url>
cd pvsp
pnpm install
```

### 2. Configure Environment

Run the setup script to generate admin credentials:

```bash
cd scripts
python setup.py
```

Then edit `backend/.env` to add your AWS credentials:

```env
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
AWS_REGION=us-east-1
S3_BUCKET_LANDING=your-landing-bucket
S3_BUCKET_OUTPUT=your-output-bucket
CLOUDFRONT_DOMAIN=your-distribution.cloudfront.net
```

### 3. Start Services

```bash
docker-compose up -d
```

This starts:
- PostgreSQL on port 5432
- Redis on port 6379
- Backend API on port 8000
- Celery worker for video processing
- Frontend on port 3000

### 4. Access the Application

- **Frontend**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **Admin Dashboard**: http://localhost:3000/admin

## Development

### Backend Only

```bash
cd backend
pip install -e ".[dev]"
uvicorn src.main:app --reload
```

### Frontend Only

```bash
cd frontend
pnpm dev
```

### Run Celery Worker

```bash
cd backend
celery -A src.tasks.worker worker --loglevel=info
```

### Database Migrations

```bash
cd backend
alembic upgrade head
```

### Seed Sample Data

```bash
cd backend
python -m src.scripts.seed
```

## Project Structure

```
pvsp/
├── frontend/                    # Next.js application
│   ├── src/
│   │   ├── app/                 # App router pages
│   │   ├── components/          # React components
│   │   └── lib/                 # API client, utilities
│   └── package.json
├── backend/                     # FastAPI application
│   ├── src/
│   │   ├── api/                 # Route handlers
│   │   ├── models/              # SQLAlchemy models
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── services/            # Business logic
│   │   ├── tasks/               # Celery tasks
│   │   └── core/                # Config, security
│   ├── migrations/              # Alembic migrations
│   └── pyproject.toml
├── scripts/                     # Setup scripts
├── docker-compose.yml
└── pnpm-workspace.yaml
```

## API Endpoints

### Public

- `GET /videos` - List videos
- `GET /videos/{id}` - Get video details
- `POST /videos/{id}/view` - Track view
- `GET /search?q=query` - Search videos
- `GET /playlists` - List playlists
- `GET /playlists/{id}` - Get playlist details

### Admin (Requires Authentication)

- `POST /auth/login` - Login
- `POST /auth/verify-mfa` - Verify MFA
- `POST /upload/initiate` - Start upload
- `POST /upload/{id}/chunk/{n}` - Upload chunk
- `POST /upload/{id}/complete` - Complete upload
- `POST /playlists` - Create playlist
- `PUT /playlists/{id}` - Update playlist
- `DELETE /playlists/{id}` - Delete playlist

## AWS Setup

### S3 Buckets

Create two S3 buckets:
1. **Landing bucket**: For uploaded videos (temporary storage)
2. **Output bucket**: For transcoded HLS content

### CloudFront Distribution

1. Create a CloudFront distribution pointing to your output bucket
2. Enable signed URLs for secure video delivery
3. Generate a key pair and configure in `.env`

## Video Processing Pipeline

1. **Upload**: Video is chunked and uploaded to S3 landing bucket
2. **Transcode**: Celery worker downloads, transcodes to HLS (360p/720p/1080p)
3. **Thumbnail**: Extract thumbnail at video midpoint
4. **Deliver**: Upload to output bucket, serve via CloudFront

## Security

- Admin authentication uses JWT + TOTP MFA
- All video URLs are signed with CloudFront
- CORS configured for frontend origin only
- Password hashes use bcrypt

## License

MIT
