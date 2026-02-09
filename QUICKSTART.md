# Quick Start Guide

## Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

## Step 2: Start the Backend

In one terminal window:

```bash
./start_backend.sh
```

Or manually:
```bash
cd backend
uvicorn main:app --reload --port 8000
```

The API will be running at `http://localhost:8000`

## Step 3: Start the Frontend

In another terminal window:

```bash
./start_frontend.sh
```

Or manually:
```bash
cd frontend
python3 -m http.server 8080
```

Then open your browser to: `http://localhost:8080`

## Step 4: Use the Application

1. Click on a puzzle set to start
2. Drag blocks to reorder them
3. Use the →/← buttons or click the indent bar to adjust indentation
4. Click "Check Answer" to verify your solution
5. The system will automatically adjust difficulty based on your performance

## Troubleshooting

**CORS Errors**: Make sure the backend is running on port 8000 and the frontend can access it. The backend is configured to allow all origins.

**Port Already in Use**: 
- Backend: Change port in `start_backend.sh` or use `--port 8001`
- Frontend: Change port in `start_frontend.sh` or use `python3 -m http.server 8081`

**Blocks Not Dragging**: Make sure JavaScript is enabled in your browser and check the browser console for errors.
