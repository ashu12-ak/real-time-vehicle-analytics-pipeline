# Real-Time Vehicle Analytics Pipeline

**Computer Vision Intern Assignment \| Elansol Technologies**

A CPU-based vehicle analytics application that receives a traffic video
as an RTSP stream, detects and tracks vehicles, estimates vehicle
colours, records line-crossing events in PostgreSQL, and displays
analytics through a React dashboard.

> **Implementation note:** This repository documents the implementation
> that was actually developed and tested in the available Windows 11 +
> WSL2 Ubuntu 24.04 environment. NVIDIA DeepStream was not integrated.
> The computer-vision pipeline uses Ultralytics YOLO, OpenCV and
> ByteTrack on CPU instead. The limitations section clearly identifies
> the differences from the assignment specification.

------------------------------------------------------------------------

## 1. Project Overview

The application demonstrates an end-to-end traffic-video analytics
workflow:

1.  FFmpeg reads a recorded traffic video and publishes it as an RTSP
    stream.
2.  MediaMTX receives and distributes the RTSP stream.
3.  The Python vision pipeline reads the RTSP stream.
4.  YOLO detects vehicles and produces bounding boxes.
5.  ByteTrack assigns tracking IDs across frames.
6.  OpenCV estimates vehicle colour using HSV-based rules.
7.  A virtual line is used to identify vehicle crossing events and
    direction.
8.  Event details are stored in PostgreSQL.
9.  FastAPI exposes REST endpoints for the dashboard.
10. React displays event totals, colour breakdown, recent database
    records and video playback.

### Implemented technology stack

  Layer                                    Technology
  ---------------------------------------- --------------------------------
  Operating environment                    Windows 11, WSL2, Ubuntu 24.04
  Video publishing                         FFmpeg
  Video streaming                          MediaMTX
  Vehicle detection                        Ultralytics YOLO11n
  Object tracking                          ByteTrack
  Image processing and colour estimation   OpenCV, HSV colour masks
  Backend API                              Python, FastAPI, Uvicorn
  Database                                 PostgreSQL
  Database connectivity                    psycopg2, python-dotenv
  Frontend                                 React, Vite, JavaScript
  Live stream playback                     HLS.js
  Version control                          Git / GitHub

------------------------------------------------------------------------

## 2. System Architecture

``` text
Traffic MP4 Video
       |
       v
     FFmpeg
       |
       | RTSP
       v
    MediaMTX
       |
       | RTSP input
       v
 Python Vision Pipeline
       |
       +--> YOLO11n vehicle detection
       |
       +--> ByteTrack object tracking
       |
       +--> OpenCV HSV colour estimation
       |
       +--> Virtual line-crossing detection
       |
       +--> PostgreSQL event insertion
       |
       +--> Processed annotated video

PostgreSQL <---- FastAPI REST API <---- React Dashboard
                                         |
                                         +--> Total event count
                                         +--> Colour breakdown
                                         +--> Recent events table
                                         +--> HLS live stream player
                                         +--> Processed video player
```

------------------------------------------------------------------------

## 3. Project Features

### Video ingestion and streaming

-   MediaMTX runs locally in Docker.
-   FFmpeg publishes a recorded MP4 traffic video to an RTSP endpoint.
-   The RTSP stream can be checked using VLC or another compatible media
    player.
-   MediaMTX also provides an HLS stream for browser playback.

### Vehicle detection and tracking

-   YOLO11n detects supported vehicle classes.
-   Bounding boxes are drawn around detected vehicles.
-   ByteTrack assigns tracking IDs to detected objects across frames.
-   The pipeline processes the stream on CPU.

### Colour estimation

-   OpenCV converts vehicle image regions into HSV colour space.
-   HSV masks and rules estimate the colours Red, Blue, White and Black.
-   The result is a rule-based colour estimate, not a separately trained
    colour-classification model.

### Line-crossing events

-   A virtual horizontal line is drawn on the processed video.
-   The pipeline checks tracked vehicle positions to identify
    line-crossing events.
-   Event details include vehicle ID, estimated colour, timestamp and
    direction.
-   A vehicle tracking ID is used to avoid repeatedly recording the same
    crossing event.

### Database and dashboard

-   PostgreSQL stores vehicle event records.
-   FastAPI provides endpoints for totals, colour summaries and recent
    events.
-   React fetches dashboard data every three seconds.
-   HLS.js is used to load the MediaMTX HLS stream in the browser
    through the Vite development-server proxy.

------------------------------------------------------------------------

## 4. Prerequisites

Install or make available:

-   Windows 11 with WSL2 and Ubuntu 24.04, or a compatible Linux
    environment
-   Docker
-   Python 3.12
-   Node.js 22 and npm
-   PostgreSQL 16 or a compatible PostgreSQL version
-   FFmpeg
-   Git
-   A code editor such as Visual Studio Code

The commands below use the project directory:

``` bash
~/vehicle-analytics
```

Expected main folders:

``` text
vehicle-analytics/
├── backend/
│   ├── venv/
│   ├── .env
│   ├── db.py
│   ├── main.py
│   └── detect.py
├── frontend/
│   ├── public/
│   │   └── videos/
│   │       └── vehicle_detection.mp4
│   ├── src/
│   │   ├── App.jsx
│   │   └── App.css
│   ├── vite.config.js
│   └── package.json
├── database/
├── videos/
│   └── traffic.mp4
└── outputs/
```

Ensure the traffic input video exists at `videos/traffic.mp4`. The
processed video is written to `outputs/vehicle_detection.mp4`.

------------------------------------------------------------------------

## 5. Installation and Configuration

### 5.1 Start MediaMTX

Run MediaMTX in Docker:

``` bash
docker run -d --name mediamtx --restart unless-stopped \
  -e MTX_RTSPTRANSPORTS=tcp \
  -e MTX_HLSALLOWORIGINS=http://localhost:5173 \
  -p 8554:8554 \
  -p 8888:8888 \
  bluenviron/mediamtx:1
```

Check that the container is running:

``` bash
docker ps
```

Useful addresses:

-   RTSP publish/read address: `rtsp://localhost:8554/vehicle`
-   HLS playlist: `http://localhost:8888/vehicle/index.m3u8`

If a container named `mediamtx` already exists, start it instead of
creating another:

``` bash
docker start mediamtx
```

### 5.2 Publish the traffic video using FFmpeg

Open a separate terminal:

``` bash
cd ~/vehicle-analytics
```

Publish and loop the traffic video:

``` bash
ffmpeg -re -stream_loop -1 \
  -i "$HOME/vehicle-analytics/videos/traffic.mp4" \
  -vf scale=1280:720 \
  -c:v libx264 -preset ultrafast -tune zerolatency \
  -an -f rtsp -rtsp_transport tcp \
  rtsp://localhost:8554/vehicle
```

Keep this terminal running while testing the vision pipeline. Stop it
with `Ctrl + C`.

Verify the RTSP stream in VLC using:

``` text
rtsp://localhost:8554/vehicle
```

### 5.3 Configure PostgreSQL

Start PostgreSQL:

``` bash
sudo service postgresql start
```

Open the PostgreSQL shell:

``` bash
sudo -u postgres psql
```

Create the database:

``` sql
CREATE DATABASE vehicle_analytics_db;
```

Connect to it:

``` sql
\c vehicle_analytics_db
```

Create the analytics table:

``` sql
CREATE TABLE vehicle_analytics (
    id SERIAL PRIMARY KEY,
    vehicle_id INTEGER NOT NULL,
    color VARCHAR(50),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    direction VARCHAR(20)
);
```

Exit PostgreSQL:

``` sql
\q
```

Set a password for the PostgreSQL user if one has not already been
configured:

``` bash
sudo -u postgres psql
```

``` sql
ALTER USER postgres WITH PASSWORD 'YOUR_LOCAL_PASSWORD';
\q
```

Create `backend/.env` with the local database settings:

``` env
DB_NAME=vehicle_analytics_db
DB_USER=postgres
DB_PASSWORD=YOUR_LOCAL_PASSWORD
DB_HOST=localhost
DB_PORT=5432
```

Replace `YOUR_LOCAL_PASSWORD` with the password configured on your
machine. Do not commit `.env` or real database passwords to GitHub.

### 5.4 Set up the Python backend

Open a new terminal:

``` bash
cd ~/vehicle-analytics/backend
```

Create and activate a virtual environment if it does not already exist:

``` bash
python3.12 -m venv venv
source venv/bin/activate
```

Upgrade pip:

``` bash
python -m pip install --upgrade pip
```

Install the Python packages used by the application:

``` bash
pip install fastapi uvicorn[standard] python-dotenv psycopg2-binary opencv-python ultralytics lap
```

Install CPU-only PyTorch if it is not already installed:

``` bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

The YOLO model file `yolo11n.pt` is downloaded by Ultralytics when
required and when internet access is available.

### 5.5 Set up the React frontend

Open another terminal:

``` bash
cd ~/vehicle-analytics/frontend
```

Use Node.js 22 if NVM is installed:

``` bash
source ~/.bashrc
nvm use 22
```

Install frontend dependencies:

``` bash
npm install
```

Install HLS.js:

``` bash
npm install hls.js
```

### 5.6 Configure the Vite proxy for HLS

The frontend uses a Vite proxy so that the browser can request the HLS
playlist through the frontend development server.

`frontend/vite.config.js`:

``` javascript
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    proxy: {
      '/vehicle': {
        target: 'http://localhost:8888',
        changeOrigin: true,
        secure: false,
      },
    },
  },
})
```

The HLS URL used in React is:

``` javascript
const HLS_URL = "/vehicle/index.m3u8";
```

------------------------------------------------------------------------

## 6. Running the Application

Run each service in its own terminal. Keep the MediaMTX container
running.

### Terminal 1 --- PostgreSQL

``` bash
sudo service postgresql start
```

### Terminal 2 --- MediaMTX

If the container is stopped:

``` bash
docker start mediamtx
```

### Terminal 3 --- FFmpeg RTSP publisher

``` bash
cd ~/vehicle-analytics
ffmpeg -re -stream_loop -1 \
  -i "$HOME/vehicle-analytics/videos/traffic.mp4" \
  -vf scale=1280:720 \
  -c:v libx264 -preset ultrafast -tune zerolatency \
  -an -f rtsp -rtsp_transport tcp \
  rtsp://localhost:8554/vehicle
```

### Terminal 4 --- Vehicle detection pipeline

``` bash
cd ~/vehicle-analytics/backend
source venv/bin/activate
python detect.py
```

The detection script reads the RTSP stream, runs vehicle detection and
tracking, estimates colours, checks line crossings, writes event records
to PostgreSQL and creates an annotated output video.

### Terminal 5 --- FastAPI backend

``` bash
cd ~/vehicle-analytics/backend
source venv/bin/activate
uvicorn main:app --reload
```

Backend API:

``` text
http://127.0.0.1:8000
```

Interactive API documentation:

``` text
http://127.0.0.1:8000/docs
```

### Terminal 6 --- React frontend

``` bash
cd ~/vehicle-analytics/frontend
source ~/.bashrc
nvm use 22
npm run dev
```

Open the dashboard:

``` text
http://localhost:5173
```

------------------------------------------------------------------------

## 7. Backend API Endpoints

  Method   Endpoint          Purpose
  -------- ----------------- --------------------------------------------
  GET      `/`               Check whether the API is running
  GET      `/api/vehicles`   Retrieve recent vehicle event records
  GET      `/api/total`      Retrieve the total number of stored events
  GET      `/api/colors`     Retrieve the event count grouped by colour

The React dashboard requests these endpoints every three seconds.

------------------------------------------------------------------------

## 8. Database Verification

Connect to the database:

``` bash
sudo -u postgres psql -d vehicle_analytics_db
```

View the latest records:

``` sql
SELECT *
FROM vehicle_analytics
ORDER BY id DESC
LIMIT 10;
```

View the total number of stored records:

``` sql
SELECT COUNT(*) FROM vehicle_analytics;
```

View event counts by colour:

``` sql
SELECT color, COUNT(*)
FROM vehicle_analytics
GROUP BY color;
```

Exit:

``` sql
\q
```

**Data note:** If sample/demo rows have been inserted for testing,
identify them as sample data. Do not describe them as actual detections.
Actual pipeline events are generated when the tracked vehicle crosses
the configured line.

------------------------------------------------------------------------

## 9. Output

The vision pipeline creates an annotated video at:

``` text
outputs/vehicle_detection.mp4
```

The frontend also serves the dashboard video from:

``` text
frontend/public/videos/vehicle_detection.mp4
```

If the output video is updated, copy the latest output into the frontend
public video folder when required:

``` bash
cp outputs/vehicle_detection.mp4 frontend/public/videos/vehicle_detection.mp4
```

------------------------------------------------------------------------

## 10. Troubleshooting

### MediaMTX container is already present

``` bash
docker ps -a
docker start mediamtx
```

### RTSP stream is not available

-   Confirm that the MediaMTX container is running.
-   Confirm that the FFmpeg publishing command is still running.
-   Verify the RTSP URL is `rtsp://localhost:8554/vehicle`.
-   Check MediaMTX logs:

``` bash
docker logs mediamtx
```

### PostgreSQL connection error

``` bash
sudo service postgresql start
```

Check that the database name, username, password, host and port in
`backend/.env` match the local PostgreSQL configuration.

### Backend API is not reachable

-   Activate the backend virtual environment.
-   Confirm that Uvicorn is running on port 8000.
-   Open `http://127.0.0.1:8000/docs`.

### Frontend dependency or Node version issue

``` bash
source ~/.bashrc
nvm use 22
npm install
npm run dev
```

### HLS playback issue

-   Confirm that MediaMTX and FFmpeg are running.
-   Confirm that the Vite proxy is configured in `vite.config.js`.
-   Confirm that React uses `/vehicle/index.m3u8` rather than a direct
    cross-origin URL.
-   Inspect the browser console and MediaMTX logs if playback stalls.

------------------------------------------------------------------------

## 11. Assignment Requirement Status and Implementation Limitations

The original assignment specifies NVIDIA DeepStream components including
`nvstreammux`, `nvinfer`, `nvtracker` and `nvdsanalytics` or a custom
probe. It also asks for a secondary colour classifier and asynchronous
database insertion.

The implementation delivered in this repository uses a CPU-based
alternative. The following table transparently distinguishes implemented
work from requirements that were not completed.

  -----------------------------------------------------------------------
  Assignment area                     Implementation status
  ----------------------------------- -----------------------------------
  MediaMTX RTSP ingestion             Implemented and tested

  FFmpeg MP4-to-RTSP publishing       Implemented and tested

  Vehicle detection                   Implemented using YOLO11n on CPU

  Bounding-box overlay                Implemented

  Multi-object tracking               Implemented using ByteTrack

  Vehicle colour estimation           Implemented using OpenCV HSV rules

  Line-crossing event logic           Implemented

  PostgreSQL event storage            Implemented; event inserts are
                                      synchronous

  FastAPI endpoints                   Implemented

  React dashboard and recent-events   Implemented
  table                               

  HLS player integration              Integrated; playback stability may
                                      depend on stream conditions

  NVIDIA DeepStream pipeline          Not implemented

  `nvstreammux`, `nvinfer`,           Not used
  `nvtracker`, `nvdsanalytics`        

  Separate trained secondary          Not implemented; HSV rule-based
  vehicle-colour classifier           estimation is used

  Asynchronous database insertion /   Not implemented; current event
  ZeroMQ writer                       insertion is synchronous
  -----------------------------------------------------------------------

### Why DeepStream was not used

The development environment used for this implementation was Windows 11
with WSL2 Ubuntu 24.04 and CPU-based processing. A compatible NVIDIA
DeepStream environment and GPU setup were not available for this
implementation. Therefore, YOLO11n, OpenCV and ByteTrack were used as a
CPU-based alternative to demonstrate the main video analytics workflow.

This is an implementation limitation, not a claim that the DeepStream
requirement has been fulfilled. The project should be described as a
CPU-based alternative implementation.

### Database insertion limitation

The current detection pipeline writes an event to PostgreSQL directly
when a line-crossing event is identified. The insert/commit operation is
synchronous. An asynchronous queue or ZeroMQ-based database writer, as
suggested in the assignment, has not been implemented.

### Colour estimation limitation

Vehicle colour is estimated using HSV masks and rules on the detected
image region. It is not a separately trained secondary neural-network
classifier.

------------------------------------------------------------------------

## 12. Security and Repository Notes

Before publishing the repository:

-   Do not upload `.env`, passwords or private credentials.
-   Do not upload the Python virtual environment (`venv/`).
-   Avoid committing temporary files, cache folders and unnecessary
    large model files.
-   Include the source code, configuration examples and this README.
-   Add a `.gitignore` file.

Example `.gitignore`:

``` gitignore
# Python
__pycache__/
*.py[cod]
venv/
.env

# Node
node_modules/
dist/

# Model weights and generated output
*.pt
outputs/
```

If the assignment reviewer needs to run the project, provide the
required traffic video and model file through an approved repository or
download method, subject to file-size limits and licensing.

------------------------------------------------------------------------

## 13. Conclusion

This project demonstrates a complete CPU-based vehicle analytics
workflow connecting video publishing, RTSP streaming, object detection,
multi-object tracking, rule-based colour estimation, line-crossing event
generation, PostgreSQL storage, REST APIs and a React dashboard.

The implementation and its limitations are documented transparently so
that reviewers can distinguish the working features from the
DeepStream-specific and asynchronous-processing requirements that remain
incomplete.

**Project Title:** Real-Time Vehicle Analytics Pipeline\
**Assignment:** Computer Vision Intern\
**Organization:** Elansol Technologies
