# AI Image Understanding & Content Matching Engine

An AI-powered image relevance and auto-tagging engine that analyzes uploaded images, generates visual metadata, and matches images with text-based content using semantic similarity and intelligent subject validation.

**Project:** FlyRank Backend AI Engineering Capstone  
**Repository:** [flyrank-capstone-image-relevance](https://github.com/Aayush9-spec/flyrank-capstone-image-relevance)

---

## Overview

The Image Relevance & Auto-Tagging Engine automates the process of understanding images and identifying their relevance to written content.

Users can create text-based posts and upload images. The system processes each image, extracts visual information, generates captions and attributes, creates embeddings, and ranks relevant images against posts.

A validation layer checks whether the identified image subjects match the subjects requested in the post. This helps prevent semantically similar but visually irrelevant images from being recommended.

The application also supports human review, asynchronous processing, batch uploads, and job progress tracking.

## Key Features

- **AI Image Understanding:** Generates image captions, subjects, categories, and visual attributes.
- **Automatic Tagging:** Extracts meaningful tags from uploaded images.
- **Semantic Matching:** Uses embeddings and cosine similarity to identify relevant images.
- **Subject Validation:** Detects mismatches between requested and identified subjects.
- **Confidence Filtering:** Rejects images with insufficient visual-analysis confidence.
- **Intelligent Ranking:** Returns ranked image suggestions with similarity scores.
- **Human-in-the-Loop Review:** Supports approval and rejection of suggested matches.
- **Asynchronous Processing:** Processes image-analysis jobs in the background.
- **Batch Upload:** Supports multiple image uploads with shared batch tracking.
- **Progress Monitoring:** Tracks completed, pending, processing, and failed jobs.
- **Multi-Tenant Support:** Includes tenant-level data isolation.
- **API Documentation:** Provides interactive Swagger documentation.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| API Validation | Pydantic |
| AI / Vision | Project-configured vision provider |
| Semantic Search | Text embeddings, cosine similarity |
| Background Processing | Database-backed job processing |
| Testing | Pytest |
| Containerization | Docker, Docker Compose |
| API Documentation | Swagger UI, OpenAPI |

## System Architecture

```text
             CLIENT / API REQUEST
                     |
                     v
               FastAPI Backend
                     |
          +----------+----------+
          |                     |
          v                     v
      Post Creation         Image Upload
          |                     |
          v                     v
   Text Embedding        Background Job Queue
          |                     |
          |                     v
          |              Image Processing Worker
          |                     |
          |              +------+------+
          |              |             |
          |              v             v
          |         AI Vision       Auto Tagging
          |              |             |
          |              +------+------+
          |                     |
          |                     v
          |              Image Embedding
          |                     |
          +----------+----------+
                     |
                     v
             Semantic Matching
                     |
                     v
             Subject Validation
                     |
                     v
              Ranked Suggestions
                     |
                     v
               Human Review
                     |
                     v
                PostgreSQL
```

## Project Workflow

1. A user creates a post containing a title, description, and optional category.
2. The application generates a semantic embedding for the post.
3. An image is uploaded through the image-upload API.
4. The upload creates a background processing job.
5. The worker analyzes the image and generates visual metadata.
6. The system stores image captions, subjects, categories, attributes, tags, and embeddings.
7. The matching engine compares image and post embeddings.
8. Subject-validation rules check whether the image actually represents the requested subject.
9. Images are ranked using similarity scores and validation results.
10. Users can approve or reject suggestions through the review API.

## Installation and Setup

### Prerequisites

- Python 3.10 or later
- PostgreSQL 16 or later
- Docker Desktop
- Git
- Required AI provider credentials

### 1. Clone the repository

```bash
git clone https://github.com/Aayush9-spec/flyrank-capstone-image-relevance.git

cd flyrank-capstone-image-relevance
```

### 2. Create a virtual environment

```bash
python3 -m venv venv

source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Update `.env` with the required database connection details and AI provider credentials.

**Important:** Never commit `.env` or private API keys to GitHub.

### 5. Start PostgreSQL

```bash
docker compose up -d
```

### 6. Run database migrations

```bash
alembic upgrade head
```

### 7. Start the FastAPI application

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The API will be available at:

`http://127.0.0.1:8000`

## API Documentation

Interactive API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI Schema: `http://127.0.0.1:8000/openapi.json`

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Health check |
| POST | `/posts` | Create a content post |
| POST | `/images/upload` | Upload an image |
| POST | `/images/batch-upload` | Upload multiple images |
| GET | `/images/{image_id}` | Retrieve image metadata |
| POST | `/matching/{post_id}` | Generate ranked image matches |
| PATCH | `/reviews/{suggestion_id}` | Approve or reject a suggestion |
| GET | `/jobs/{job_id}` | Retrieve job status |
| GET | `/jobs/batch/progress` | Retrieve batch progress |

### Example API Requests

**Create a post**

```bash
curl -X POST http://127.0.0.1:8000/posts \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Fox Wildlife Photography",
    "content": "Looking for clear photographs of red foxes in natural forest habitats.",
    "category": "Wildlife"
  }'
```

**Upload an image**

```bash
curl -X POST http://127.0.0.1:8000/images/upload \
  -F "file=@test-fox.jpg"
```

**Generate image matches**

```bash
curl -X POST "http://127.0.0.1:8000/matching/1?tenant_id=1&limit=10"
```

**Approve a suggestion**

```bash
curl -X PATCH "http://127.0.0.1:8000/reviews/1?tenant_id=1" \
  -H "Content-Type: application/json" \
  -d '{"decision":"approve"}'
```

**Reject a suggestion**

```bash
curl -X PATCH "http://127.0.0.1:8000/reviews/1?tenant_id=1" \
  -H "Content-Type: application/json" \
  -d '{"decision":"reject"}'
```

Replace example IDs with IDs returned by your API.

## Testing

The project uses Pytest for automated testing.

Run the complete test suite:

```bash
pytest -v
```

### Verified Test Results

**37 tests passed, 0 failed.**

Test coverage includes:

- Image upload and batch upload.
- Embedding similarity calculations.
- Background worker processing and retries.
- Image metadata retrieval.
- Job progress tracking.
- Semantic image matching.
- Subject mismatch detection.
- Vehicle and animal subtype validation.
- Vision confidence filtering.
- Review approval and rejection.
- Tenant isolation.

### Live Integration Verification

The application was also verified through live API requests:

- Post creation and embedding generation.
- Image upload and background processing.
- Image caption and metadata generation.
- Semantic image matching and ranking.
- Rejection of irrelevant images.
- Approval and rejection through review APIs.
- Review status persistence in PostgreSQL.
- Batch processing progress: 100% completed.
- API health check: healthy.

## Database

The application uses PostgreSQL with SQLAlchemy and Alembic.

Core database tables include:

- `tenants`
- `posts`
- `post_embeddings`
- `images`
- `image_embeddings`
- `image_tags`
- `tags`
- `suggestions`
- `jobs`
- `cost_logs`

Database schema changes are managed through Alembic migrations.

## Project Structure

```text
flyrank-capstone-image-relevance/
│
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── workers/
│   └── main.py
│
├── migrations/
│   └── versions/
│
├── scripts/
│   └── evaluation/
│
├── tests/
│
├── data/
│   └── images/
│
├── docker-compose.yml
├── Dockerfile
├── alembic.ini
├── pytest.ini
├── requirements.txt
├── .env.example
└── README.md
```

*Note: Local datasets, environment files, and backups are not included in the public repository.*

## Future Improvements

- Add advanced multimodal embedding models.
- Improve fine-grained object detection and subject verification.
- Implement vector database integration for large-scale similarity search.
- Add configurable matching thresholds.
- Improve background worker scalability.
- Introduce caching for frequently requested matches.
- Add monitoring, observability, and performance metrics.
- Build a frontend dashboard for image management and human review.

## Author

**Aayush Kumar Singh**

B.Tech Computer Science and Engineering

- GitHub: [Aayush9-spec](https://github.com/Aayush9-spec)
- LinkedIn: [aayush9-spec](https://www.linkedin.com/in/aayush9-spec)

---

**Developed as part of the FlyRank Backend AI Engineering Capstone Project.**