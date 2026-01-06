# Agentic Automated Course Builder

A sophisticated LangGraph-powered pipeline for generating pedagogically intentional courses with AI-driven content creation, verification, and publishing capabilities.

## 🚀 Overview

The Agentic Course Builder is an advanced AI system that automates the entire course creation process, from initial topic specification to final publication. Built with LangGraph for orchestration, it leverages multiple AI agents to research, structure, write, and verify educational content while maintaining pedagogical best practices.

### Key Features

- **AI-Powered Content Generation**: Uses LLMs to create comprehensive educational content including lessons, exercises, and resources
- **Pedagogical Intelligence**: Implements multiple teaching archetypes (project-first, concept-first, etc.) tailored to different learning styles
- **Automated Research**: Fetches and curates relevant resources from the web using integrated search capabilities
- **Quality Assurance**: Multi-stage verification for link validity, curriculum coherence, and educational integrity
- **Flexible Deployment**: Docker-based deployment with support for local development and cloud hosting (fly.io)
- **Streaming API**: Real-time progress updates via Server-Sent Events
- **Modular Architecture**: Extensible node-based design for easy customization

## 🏗️ Architecture

The system uses a **LangGraph** orchestration pattern with the following key components:

### Core Graph Nodes
- **Ingest**: Processes course requests and initial parameters
- **Pedagogy Router**: Determines optimal teaching approach based on audience and goals
- **Syllabus Architect**: Creates comprehensive course structure and learning objectives
- **Module Fanout**: Breaks syllabus into manageable learning modules
- **Module Processor**: Generates individual lessons, exercises, and resources
- **Course Editor**: Refines and polishes content for consistency
- **Link Verifier**: Validates all external links and resources
- **Curriculum Verifier**: Ensures educational coherence and completeness
- **Publisher**: Formats and prepares final course output

### Supported Pedagogy Archetypes
- **Psych First**: Psychological/motivational approach
- **Concept First**: Theory-first methodology
- **Project First**: Learn-by-doing approach
- **Toolchain First**: Tool-focused learning
- **Exam First**: Assessment-driven approach
- **Case Study First**: Real-world examples

## 🤖 AI Models and Tasks

The system leverages different AI models across the course generation pipeline, each specialized for specific tasks:

### **Pedagogy Router Model**
**Task**: Analyzes course specifications and selects optimal teaching approaches
- **Input**: Course topic, audience level, learning goals, constraints
- **Output**: Primary/secondary pedagogy archetypes with fit scores
- **Expertise**: Instructional design, learning theory, audience analysis
- **Decision Factors**: Domain type, time constraints, assessment needs, motivation

### **Syllabus Architect Model**
**Task**: Creates comprehensive course structure and learning objectives
- **Input**: Course request + selected pedagogy approach
- **Output**: Module plans, learning objectives, concept anchors
- **Expertise**: Curriculum design, Bloom's Taxonomy, progressive learning
- **Design Principles**: Coherent modules, measurable objectives, prerequisite chains

### **Lesson Writer Model**
**Task**: Generates engaging lesson content in markdown format
- **Input**: Module plans, learning objectives, pedagogy guidelines
- **Output**: Structured lessons with sections (intro, concepts, examples, practice)
- **Expertise**: Educational content writing, clear explanations, examples
- **Writing Style**: Conversational tone, concrete examples, formatting for readability

### **Exercise Designer Model**
**Task**: Creates practice exercises and assessments
- **Input**: Module concepts, learning objectives, difficulty level
- **Output**: Quizzes, coding exercises, projects, reflections
- **Expertise**: Educational assessment, scaffolding, authentic tasks
- **Exercise Types**: Multiple choice, coding challenges, multi-step projects

### **Resource Finder Model**
**Task**: Searches and curates external learning resources
- **Input**: Module topics and descriptions
- **Output**: Relevant articles, videos, documentation, tutorials
- **Expertise**: Web search, resource evaluation, content curation
- **Search Strategy**: Topic-based queries with relevance scoring

### **Course Editor Model**
**Task**: Reviews and improves course quality based on verification feedback
- **Input**: Generated course + verification issues
- **Output**: Improved course with addressed gaps
- **Expertise**: Quality assurance, pedagogical coherence, learner experience
- **Focus Areas**: Coverage gaps, difficulty progression, prerequisite relationships

### **Verification Models**
**Task**: Quality assurance and validation checks

#### **Link Verifier**
- **Task**: Validates all external links and resources
- **Checks**: URL accessibility, content relevance, quality scoring

#### **Curriculum Verifier**
- **Task**: Ensures educational coherence and completeness
- **Checks**: Goal coverage, difficulty progression, prerequisite chains, pedagogical alignment

### **Model Configuration**
- **Primary Providers**: OpenAI (GPT-4o, GPT-4o-mini), Anthropic (Claude)
- **Specialization**: Each model uses system prompts tailored to its specific task
- **Quality Controls**: Structured outputs with JSON schemas, validation checks
- **Fallback**: Mock providers for development and testing

## 🛠️ Tech Stack

- **Backend**: FastAPI with async/await support
- **AI Orchestration**: LangGraph for complex workflow management
- **LLM Providers**: OpenAI (GPT-4), Anthropic (Claude)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Caching**: Redis for performance optimization
- **Search**: Serper/Brave APIs for web research
- **Deployment**: Docker + Docker Compose, fly.io cloud support
- **Testing**: pytest with async support
- **Code Quality**: ruff for formatting, mypy for type checking

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Docker and Docker Compose
- API keys for LLM and search providers

### Installation

1. **Clone and Setup**
```bash
git clone <repository-url>
cd agentic-course-builder
make setup  # Creates .env from .env.example
```

2. **Configure Environment**
```bash
# Edit .env with your API keys
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key-here
SEARCH_PROVIDER=serper
SERPER_API_KEY=your-key-here
```

3. **Run with Docker**
```bash
make build
make run
```

4. **Access the Application**
- API: http://localhost:8000
- Interactive Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### Local Development

```bash
# Install dependencies locally
make install

# Run the main script
python -m src.main

# Or start the API server
uvicorn src.api.app:app --reload
```

## 📖 Usage Example

```python
from src.graph.course_builder_graph import build_course_graph
from src.schemas.state import CourseRequest, AudienceLevel, CourseConstraints

# Create the course graph
graph = build_course_graph()

# Define course requirements
request = CourseRequest(
    topic="Python programming for beginners",
    target_audience=AudienceLevel.BEGINNER,
    goals=["Write Python scripts", "Use basic data structures"],
    constraints=CourseConstraints(total_duration_weeks=8, hours_per_week=5),
    tone_preference="friendly and practical",
)

# Generate the course
result = await graph.ainvoke({"course_request": request})
print(result["final_course"])
```

## 🔧 Configuration

### Environment Variables

Key configuration options in `.env`:

```bash
# Provider Selection
LLM_PROVIDER=openai              # Options: mock, openai, anthropic
SEARCH_PROVIDER=serper          # Options: mock, serper, brave
FETCH_PROVIDER=httpx             # Options: mock, httpx

# API Keys
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key
SERPER_API_KEY=your-key

# Models (optional)
OPENAI_MODEL=gpt-4o             # Options: gpt-4o, gpt-4o-mini, gpt-4-turbo

# Database (for production)
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
```

## 🚀 Deployment

### Local Docker
```bash
make build    # Build image
make run      # Start services
make health   # Verify deployment
```

### Cloud (fly.io)
```bash
make deploy      # Deploy to fly.io
make fly-status  # Check deployment
make fly-logs    # View logs
```

## 📚 Documentation

- **[Architecture Guide](docs/architecture.md)** - System design and patterns
- **[API Reference](docs/API_REFERENCE.md)** - Complete API documentation
- **[Deployment Guide](docs/DEPLOYMENT.md)** - Detailed deployment instructions
- **[Quick Start](docs/QUICK_START.md)** - Rapid setup guide
- **[Pedagogy Guide](docs/pedagogy_guide.md)** - Learning methodology documentation

## 🧪 Development

### Running Tests
```bash
make test        # Run all tests
make check       # Format, type-check, and test
```

### Code Quality
```bash
make format      # Format code with ruff
make typecheck   # Type checking with mypy
```

### Project Structure
```
src/
├── api/          # FastAPI application and routes
├── graph/        # LangGraph orchestration and routing
├── nodes/        # Individual processing nodes
├── schemas/      # Pydantic models and state definitions
├── tools/        # Utility functions and abstractions
├── database/     # Database models and connections
├── pedagogy/     # Educational methodology implementations
└── verification/ # Quality assurance and validation
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run `make check` to ensure quality
5. Submit a pull request

## 📄 License

MIT License - see LICENSE file for details.

## 🔗 Related Projects

This implementation follows the LangGraph patterns and modern AI agent architectures for educational content generation.
