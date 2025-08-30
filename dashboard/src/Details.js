import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import "./Details.css";

const API_BASE = "http://localhost:5000";

function Details() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);

  useEffect(() => {
    fetch(`${API_BASE}/alerts/${id}`)
      .then((res) => res.json())
      .then((d) => setData(d))
      .catch(console.error);
  }, [id]);

  if (!data) return <div className="loading">Loading...</div>;

  // Convert data object into array of key-value pairs for table
  const rows = Object.entries(data);

  return (
    <div className="details-container">
      <h1>{data.event ?? "Alert Details"}</h1>

      {data.image && (
        <div className="image-container">
          <img
            src={`${API_BASE}/images/${data.image}`}
            alt={data.event}
            className="alert-image"
          />
        </div>
      )}

      <table className="details-table">
        <tbody>
          {rows.map(([key, value]) => (
            <tr key={key}>
              <th>{key}</th>
              <td>{value?.toString()}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <button className="back-btn" onClick={() => navigate(-1)}>
        Back
      </button>
    </div>
  );
}

export default Details;
