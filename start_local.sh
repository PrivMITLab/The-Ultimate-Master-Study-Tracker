#!/bin/bash

# =====================================================================
# FlowTrack Pro - Cross-Platform Local Development Launcher
# =====================================================================
# Starts both backend and frontend services
# Usage: bash start_local.sh
# =====================================================================

set -e

echo ""
echo "============================================================"
echo "  FlowTrack Pro - Starting Local Services"
echo "============================================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "[ERROR] Virtual environment not found!"
    echo "Run 'bash setup.sh' first to install dependencies."
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Shutting down FlowTrack..."
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}

# Set up trap to cleanup on script exit
trap cleanup EXIT INT TERM

# Start backend
echo "[1/2] Starting Python backend on port 5001..."
python activity_tracker.py &
BACKEND_PID=$!
echo "     Backend PID: $BACKEND_PID"

sleep 2

# Check if backend started
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo "[ERROR] Backend failed to start"
    exit 1
fi

# Start frontend
echo "[2/2] Starting frontend dev server..."
npm run dev &
FRONTEND_PID=$!
echo "     Frontend PID: $FRONTEND_PID"

sleep 3

echo ""
echo "============================================================"
echo "  Services Running!"
echo "============================================================"
echo ""
echo "Backend:  http://localhost:5001"
echo "Frontend: http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both services"
echo ""

# Wait for both processes
wait
