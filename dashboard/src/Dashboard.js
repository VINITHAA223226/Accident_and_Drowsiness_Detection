// src/components/Dashboard.js
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import "./Dashboard.css";


const API_BASE = "http://localhost:5000";

function StatusCard({ title, value, subtitle, color }) {
  return (
    <div className="card" style={{ borderColor: color }}>
      <h3>{title}</h3>
      <p className="value">{value}</p>
      {subtitle && <p className="subtitle">{subtitle}</p>}
    </div>
  );
}

export default function Dashboard() {
  const [accident, setAccident] = useState(null);
  const [drowsy, setDrowsy] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [lastUpdated, setLastUpdated] = useState(null);

  async function fetchStatus() {
    try {
      const [accRes, dRes, aRes] = await Promise.all([
        fetch(`${API_BASE}/accident_status`),
        fetch(`${API_BASE}/drowsiness_status`),
        fetch(`${API_BASE}/alerts`)
      ]);
      const accJson = await accRes.json();
      const dJson = await dRes.json();
      const aJson = await aRes.json();
      setAccident(accJson);
      setDrowsy(dJson);
      setAlerts(aJson || []);
      setLastUpdated(new Date().toLocaleString());
    } catch (e) {
      console.error("API fetch error:", e);
    }
  }

  useEffect(() => {
    fetchStatus();
    const id = setInterval(fetchStatus, 3000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="container">
      <header>
        <h1>🚨 Accident & Drowsiness Dashboard</h1>
        <div className="updated">Last update: {lastUpdated || "—"}</div>
      </header>

      <div className="grid">
        <StatusCard
          title="Accident Detection"
value={accident && accident.probability !== undefined ? `${accident.probability}%` : "Safe"}
          subtitle={accident && accident.timestamp ? `At ${accident.timestamp}` : ""}
          color={accident && accident.probability > 50 ? "#e74c3c" : "#2ecc71"}
        />
        <StatusCard
          title="Drowsiness Score"
          value={drowsy && drowsy.score !== undefined ? drowsy.score : "—"}
          subtitle={drowsy && drowsy.timestamp ? `At ${drowsy.timestamp}` : ""}
          color={drowsy && drowsy.score > 15 ? "#f39c12" : "#2ecc71"}
        />
      </div>

      <section className="logs">
        <h2>Recent Alerts</h2>
        <table>
          <thead>
            <tr>
              <th>Event</th>
              <th>Probability / Score</th>
              <th>Timestamp</th>
              <th>Action</th> {/* new column */}
            </tr>
          </thead>
          <tbody>
            {alerts.length === 0 && (
              <tr>
                <td colSpan="4">No alerts yet</td>
              </tr>
            )}
            {alerts.map((a) => (
              <tr key={a._id}>
                <td>{a.event ?? "Unknown"}</td>
                <td>{a.probability ?? a.score ?? "—"}</td>
                <td>{a.timestamp ?? "—"}</td>
                <td>
                  {/* use MongoDB _id here, not array index */}
                  <Link to={`/details/${a._id}`}>View Details</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
