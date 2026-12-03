import { useMemo, useState } from "react";
import "./App.css";

const sampleReviews = [
  { id: 1, customer: "A. Thomas", product: "Wireless Headphones", rating: 5, sentiment: "Positive", date: "2026-11-28", text: "Excellent sound quality and comfortable for long use." },
  { id: 2, customer: "M. Joseph", product: "Wireless Headphones", rating: 2, sentiment: "Negative", date: "2026-11-27", text: "The battery drains too quickly. Not what I expected." },
  { id: 3, customer: "S. Nair", product: "Smart Watch", rating: 4, sentiment: "Positive", date: "2026-11-26", text: "Useful features and a clean design. Setup was easy." },
  { id: 4, customer: "R. Kumar", product: "Laptop Stand", rating: 3, sentiment: "Neutral", date: "2026-11-25", text: "It does the job, but the material feels a little light." },
  { id: 5, customer: "P. Menon", product: "Smart Watch", rating: 1, sentiment: "Negative", date: "2026-11-24", text: "The watch stopped syncing after two days." },
];

export default function App() {
  const [reviews, setReviews] = useState(sampleReviews);
  const [sentiment, setSentiment] = useState("All");
  const [search, setSearch] = useState("");
  const [selectedReview, setSelectedReview] = useState(null);

  const filteredReviews = useMemo(() => {
    return reviews.filter((review) => {
      const matchesSentiment = sentiment === "All" || review.sentiment === sentiment;
      const query = search.toLowerCase();
      const matchesSearch =
        review.text.toLowerCase().includes(query) ||
        review.product.toLowerCase().includes(query) ||
        review.customer.toLowerCase().includes(query);
      return matchesSentiment && matchesSearch;
    });
  }, [reviews, sentiment, search]);

  const positive = reviews.filter((r) => r.sentiment === "Positive").length;
  const negative = reviews.filter((r) => r.sentiment === "Negative").length;
  const neutral = reviews.filter((r) => r.sentiment === "Neutral").length;

  function importCsv(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = () => {
      const lines = String(reader.result).trim().split(/\r?\n/);
      const rows = lines.slice(1).map((line, index) => {
        const [customer, product, rating, text] = line.split(",").map((value) => value.trim());
        const score = Number(rating) || 3;
        return {
          id: Date.now() + index,
          customer: customer || `Customer ${index + 1}`,
          product: product || "Unspecified product",
          rating: score,
          sentiment: score >= 4 ? "Positive" : score <= 2 ? "Negative" : "Neutral",
          date: new Date().toISOString().slice(0, 10),
          text: text || "",
        };
      });
      if (rows.length) setReviews(rows);
    };
    reader.readAsText(file);
    event.target.value = "";
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">R</span><span>Review Insights</span></div>
        <div className="nav-label">WORKSPACE</div>
        <button className="nav-item active">▦ <span>Overview</span></button>
        <button className="nav-item" onClick={() => document.getElementById("reviews")?.scrollIntoView({ behavior: "smooth" })}>▤ <span>Reviews</span></button>
        <div className="sidebar-bottom">
          <div className="status-dot" />
          <div><strong>Demo workspace</strong><small>Sample review data</small></div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div><span className="eyebrow">ANALYTICS / OVERVIEW</span><h1>Review dashboard</h1></div>
          <label className="upload-button">＋ Import CSV<input type="file" accept=".csv,text/csv" onChange={importCsv} /></label>
        </header>

        <section className="welcome-row">
          <div><h2>Customer sentiment at a glance</h2><p>Explore review trends and understand what customers are saying.</p></div>
          <span className="date-pill">● Live dashboard</span>
        </section>

        <section className="stats-grid">
          <article className="stat-card"><div className="stat-heading">Total reviews <span>▤</span></div><strong>{reviews.length.toLocaleString()}</strong><small>Reviews in this dataset</small></article>
          <article className="stat-card"><div className="stat-heading">Positive <span className="sentiment-icon positive">↗</span></div><strong>{positive}</strong><small>{reviews.length ? Math.round((positive / reviews.length) * 100) : 0}% of reviews</small></article>
          <article className="stat-card"><div className="stat-heading">Negative <span className="sentiment-icon negative">↘</span></div><strong>{negative}</strong><small>{reviews.length ? Math.round((negative / reviews.length) * 100) : 0}% of reviews</small></article>
          <article className="stat-card"><div className="stat-heading">Neutral <span className="sentiment-icon neutral">–</span></div><strong>{neutral}</strong><small>{reviews.length ? Math.round((neutral / reviews.length) * 100) : 0}% of reviews</small></article>
        </section>

        <section className="content-panel" id="reviews">
          <div className="panel-header">
            <div><h2>Customer reviews</h2><p>Search, filter, and inspect individual feedback.</p></div>
            <div className="filters">
              <input aria-label="Search reviews" placeholder="Search reviews..." value={search} onChange={(event) => setSearch(event.target.value)} />
              <select aria-label="Filter sentiment" value={sentiment} onChange={(event) => setSentiment(event.target.value)}>
                <option>All</option><option>Positive</option><option>Neutral</option><option>Negative</option>
              </select>
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead><tr><th>CUSTOMER</th><th>PRODUCT</th><th>RATING</th><th>SENTIMENT</th><th>REVIEW</th><th>DATE</th></tr></thead>
              <tbody>
                {filteredReviews.map((review) => (
                  <tr key={review.id} onClick={() => setSelectedReview(review)}>
                    <td><span className="avatar">{review.customer.charAt(0)}</span>{review.customer}</td>
                    <td>{review.product}</td>
                    <td><span className="stars">{"★".repeat(review.rating)}<span className="empty-stars">{"★".repeat(5 - review.rating)}</span></span></td>
                    <td><span className={`sentiment-badge ${review.sentiment.toLowerCase()}`}>{review.sentiment}</span></td>
                    <td className="review-text">{review.text}</td>
                    <td>{review.date}</td>
                  </tr>
                ))}
                {!filteredReviews.length && <tr><td colSpan="6" className="empty-state">No reviews match your filters.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="table-footer">Showing {filteredReviews.length} of {reviews.length} reviews <span>Click a row to view details</span></div>
        </section>

        {selectedReview && (
          <div className="modal-backdrop" onClick={() => setSelectedReview(null)}>
            <section className="review-modal" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}>
              <button className="close-button" onClick={() => setSelectedReview(null)}>×</button>
              <span className={`sentiment-badge ${selectedReview.sentiment.toLowerCase()}`}>{selectedReview.sentiment}</span>
              <h2>Review details</h2>
              <p className="modal-product">{selectedReview.product} · {selectedReview.date}</p>
              <div className="modal-rating">{"★".repeat(selectedReview.rating)}{"☆".repeat(5 - selectedReview.rating)}</div>
              <blockquote>{selectedReview.text}</blockquote>
              <p className="modal-customer">Submitted by {selectedReview.customer}</p>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}