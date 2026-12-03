
import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";
import "./App.css";

const API = "http://127.0.0.1:8000";
const DETECTION_VIDEO = "/videos/vehicle_detection.mp4";
const HLS_URL = "/vehicle/index.m3u8";

const headingStyle = {
  color: "#1E293B",
  fontWeight: "700"
};

function HlsPlayer() {
  const videoRef = useRef(null);
  const [status, setStatus] = useState("Connecting to HLS stream...");

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    let hls;

    if (Hls.isSupported()) {
      hls = new Hls({
        enableWorker: true,
        lowLatencyMode: false,
        liveSyncDurationCount: 5,
        liveMaxLatencyDurationCount: 10,
        maxBufferLength: 30,
        maxMaxBufferLength: 60,
        backBufferLength: 30,
        nudgeMaxRetry: 10
      });

      hls.loadSource(HLS_URL);
      hls.attachMedia(video);

      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        setStatus("HLS stream connected. Press Play to watch live video.");
      });

      hls.on(Hls.Events.ERROR, (_event, data) => {
        console.error("HLS Error:", data);

        if (data.fatal) {
          setStatus(`HLS playback error: ${data.details || data.type}`);

          if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
            hls.recoverMediaError();
          } else {
            hls.startLoad();
          }
        }
      });

      hls.on(Hls.Events.MEDIA_ATTACHED, () => {
        console.log("HLS media attached successfully");
      });

    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = HLS_URL;
      setStatus("Native HLS supported. Press Play to watch live video.");

    } else {
      setStatus("This browser does not support HLS playback.");
    }

    return () => {
      if (hls) hls.destroy();

      video.removeAttribute("src");
      video.load();
    };
  }, []);

  return (
    <>
      <video
        ref={videoRef}
        controls
        autoPlay
        muted
        playsInline
        style={{
          width: "100%",
          maxHeight: "480px",
          background: "#000",
          borderRadius: "8px"
        }}
      />

      <p className="empty">{status}</p>
    </>
  );
}

function App() {
  const [total, setTotal] = useState(0);
  const [colors, setColors] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [error, setError] = useState("");

  async function fetchDashboardData() {
    try {
      const [
        totalResponse,
        colorsResponse,
        vehiclesResponse
      ] = await Promise.all([
        fetch(`${API}/api/total`),
        fetch(`${API}/api/colors`),
        fetch(`${API}/api/vehicles`)
      ]);

      if (
        !totalResponse.ok ||
        !colorsResponse.ok ||
        !vehiclesResponse.ok
      ) {
        throw new Error("API request failed");
      }

      const totalData = await totalResponse.json();
      const colorsData = await colorsResponse.json();
      const vehiclesData = await vehiclesResponse.json();

      setTotal(totalData.total_vehicles ?? 0);
      setColors(colorsData.color_breakdown ?? []);
      setVehicles(vehiclesData.vehicles ?? []);
      setError("");

    } catch (err) {
      setError("Unable to connect to backend API.");
      console.error(err);
    }
  }

  useEffect(() => {
    fetchDashboardData();

    const interval = setInterval(fetchDashboardData, 3000);

    return () => clearInterval(interval);
  }, []);

  return (
    <div className="dashboard">

      <header className="header">
        <div>
          <h1 style={headingStyle}>
            Real-Time Vehicle Analytics Pipeline
          </h1>

        </div>

        <span className="system-status">
          ● Monitoring
        </span>
      </header>

      {error && <p className="error">{error}</p>}

      <section className="summary">

        <div className="card">
          <h3 style={headingStyle}>Total Vehicle Events</h3>
          <h2 style={headingStyle}>{total}</h2>
        </div>

        <div className="card">
          <h3 style={headingStyle}>Vehicle Colours</h3>
          <h2 style={headingStyle}>{colors.length}</h2>
        </div>

      </section>

      <section className="panel">
        <h2 style={headingStyle}>Live HLS Stream</h2>

        <HlsPlayer />

        <p className="empty">
          Live video delivered by MediaMTX over HLS.
        </p>
      </section>

      <section className="panel">
        <h2 style={headingStyle}>Vehicle Detection Video</h2>

        <video
          controls
          playsInline
          preload="metadata"
          style={{
            width: "100%",
            maxHeight: "480px",
            background: "#000",
            borderRadius: "8px"
          }}
        >
          <source
            src={DETECTION_VIDEO}
            type="video/mp4"
          />

          Your browser does not support HTML video.
        </video>

        <p className="empty">
          Processed video with YOLO detection, ByteTrack IDs,
          colour labels and line-crossing overlay.
        </p>
      </section>

      <section className="panel">
        <h2 style={headingStyle}>Vehicle Colour Breakdown</h2>

        {colors.length === 0 ? (
          <p className="empty">
            No vehicle colour records available.
          </p>
        ) : (
          colors.map((item, index) => (
            <div className="color-row" key={index}>
              <span>{item.color || "Unknown"}</span>
              <strong>{item.count}</strong>
            </div>
          ))
        )}
      </section>

      <section className="panel">
        <h2 style={headingStyle}>Recent Vehicle Events</h2>

        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Vehicle ID</th>
                <th>Colour</th>
                <th>Timestamp</th>
                <th>Direction</th>
              </tr>
            </thead>

            <tbody>
              {vehicles.length === 0 ? (
                <tr>
                  <td colSpan="5" className="empty">
                    No vehicle records available yet.
                  </td>
                </tr>
              ) : (
                vehicles.map((vehicle) => (
                  <tr key={vehicle.id}>
                    <td>{vehicle.id}</td>
                    <td>{vehicle.vehicle_id}</td>
                    <td>{vehicle.color || "Unknown"}</td>
                    <td>{vehicle.timestamp || "-"}</td>
                    <td>{vehicle.direction || "-"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <footer>
        Real-Time Vehicle Analytics Pipeline
      </footer>

    </div>
  );
}

export default App;
