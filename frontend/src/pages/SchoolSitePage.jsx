import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import apiClient from "../apiClient";
import { errorText, fmtDate } from "../format";

/** The school's own public website. Families reach it at /site/<school-code>. No login. */
export default function SchoolSitePage() {
  const { slug } = useParams();
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const [slide, setSlide] = useState(0);
  const [article, setArticle] = useState(null);
  const [light, setLight] = useState(null);

  useEffect(() => { apiClient.get(`/public/sites/${slug}`).then((r) => { setD(r.data); document.title = `${r.data.school} — Official website`; }).catch((e) => setErr(errorText(e))); }, [slug]);
  useEffect(() => {
    if (!d || d.hero.length < 2) return undefined;
    const t = setInterval(() => setSlide((s) => (s + 1) % d.hero.length), 5000);
    return () => clearInterval(t);
  }, [d]);

  if (err) return <div className="site-wrap"><div className="site-empty"><h2>This school's website is not available yet.</h2><p className="muted">{err}</p></div></div>;
  if (!d) return <div className="site-wrap"><p className="muted pad">Loading…</p></div>;
  const s = d.site, accent = s.accent || "#2F5597", hero = d.hero, cur = hero[slide];
  const go = (dir) => setSlide((x) => (x + dir + hero.length) % hero.length);
  const pic = (url) => url;

  return (
    <div className="site-wrap" style={{ "--accent": accent }}>
      <header className="site-nav">
        <span className="site-brand">{d.logo && <img src={d.logo} alt="" />}<strong>{d.school}</strong></span>
        <nav>
          <a href="#news">News</a><a href="#events">Events</a><a href="#gallery">Gallery</a><a href="#contact">Contact</a>
          {s.admissionsOpen && <Link className="site-apply" to={`/apply/${slug}`}>Apply now</Link>}
        </nav>
      </header>

      {hero.length > 0 && (
        <section className="site-hero">
          <img src={pic(cur.imageUrl)} alt={cur.title} key={cur.id} />
          <div className="site-hero-text">
            <h1>{cur.title}</h1>
            {cur.subtitle && <p>{cur.subtitle}</p>}
            {cur.buttonLabel && <a className="site-btn" href={cur.buttonUrl || "#contact"}>{cur.buttonLabel}</a>}
          </div>
          {hero.length > 1 && <>
            <button className="site-arrow left" onClick={() => go(-1)} aria-label="Previous">‹</button>
            <button className="site-arrow right" onClick={() => go(1)} aria-label="Next">›</button>
            <div className="site-dots">{hero.map((h, i) => <button key={h.id} className={i === slide ? "on" : ""} onClick={() => setSlide(i)} aria-label={`Slide ${i + 1}`} />)}</div>
          </>}
        </section>
      )}

      {s.tagline && <section className="site-tagline"><h2>{s.tagline}</h2></section>}
      {s.about && <section className="site-section"><h2>About us</h2><p className="site-about">{s.about}</p></section>}

      <section className="site-section" id="news">
        <h2>News</h2>
        {d.news.length === 0 && <p className="muted">No news yet.</p>}
        <div className="site-cards">
          {d.news.map((n) => (
            <button key={n.id} className="site-card" onClick={() => apiClient.get(`/public/sites/${slug}/news/${n.id}`).then((r) => setArticle(r.data))}>
              {n.imageUrl && <img src={n.imageUrl} alt="" />}
              <strong>{n.title}</strong><span className="muted small">{fmtDate(n.publishedAt?.slice(0, 10))}</span>
            </button>
          ))}
        </div>
      </section>

      {d.events.length > 0 && (
        <section className="site-section" id="events">
          <h2>Coming up</h2>
          <div className="site-events">{d.events.map((e) => (
            <div key={e.id} className="site-event"><div className="date">{new Date(e.startsOn).getDate()}<small>{new Date(e.startsOn).toLocaleString([], { month: "short" })}</small></div>
              <div><strong>{e.title}</strong>{e.location && <div className="muted small">{e.location}</div>}</div></div>
          ))}</div>
        </section>
      )}

      {d.gallery.length > 0 && (
        <section className="site-section" id="gallery">
          <h2>Gallery</h2>
          {d.gallery.map((a) => (
            <div key={a.album} className="album"><h3>{a.album}</h3>
              <div className="site-grid">{a.images.map((g) => <button key={g.id} onClick={() => setLight(g)}><img src={g.imageUrl} alt={g.caption || a.album} loading="lazy" /></button>)}</div>
            </div>
          ))}
        </section>
      )}

      <section className="site-section" id="contact">
        <h2>Contact us</h2>
        <div className="site-contact">
          <div>{s.address && <p>📍 {s.address}</p>}{s.phone && <p>📞 <a href={`tel:${s.phone}`}>{s.phone}</a></p>}
            {s.email && <p>✉️ <a href={`mailto:${s.email}`}>{s.email}</a></p>}
            {s.whatsapp && <p>💬 <a href={`https://wa.me/${s.whatsapp.replace(/\D/g, "")}`}>WhatsApp</a></p>}
            {s.facebookUrl && <p><a href={s.facebookUrl}>Facebook</a></p>}
            {s.mapUrl && <p><a href={s.mapUrl}>Find us on the map</a></p>}</div>
          <div className="site-admit">
            <h3>Admissions</h3>
            {s.admissionsOpen ? <><p>{s.admissionsNote || "We are accepting applications."}</p><Link className="site-btn" to={`/apply/${slug}`}>Start an application</Link></>
              : <p className="muted">{s.admissionsNote || "Admissions are closed for now. Please contact us."}</p>}
          </div>
        </div>
      </section>

      <footer className="site-foot">© {d.school}. Powered by Nimbus iSukulu.</footer>

      {article && (
        <div className="site-modal" onClick={() => setArticle(null)}><div className="site-modal-body" onClick={(e) => e.stopPropagation()}>
          <button className="site-close" onClick={() => setArticle(null)}>×</button>
          {article.imageUrl && <img src={article.imageUrl} alt="" />}
          <h2>{article.title}</h2><p className="muted small">{fmtDate(article.publishedAt?.slice(0, 10))}</p><p style={{ whiteSpace: "pre-wrap" }}>{article.body}</p>
        </div></div>
      )}
      {light && (
        <div className="site-modal" onClick={() => setLight(null)}><img className="site-light" src={light.imageUrl} alt={light.caption || ""} /></div>
      )}
    </div>
  );
}
