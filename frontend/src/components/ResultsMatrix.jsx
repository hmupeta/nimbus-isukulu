import { Badge } from "./ui";

/** Students down the side, subjects across the top. Used by the class teacher and the headmaster. */
export default function ResultsMatrix({ m, onAdjust, onReturn }) {
  return (
    <div className="table-wrap">
      <table className="data-table matrix">
        <thead>
          <tr>
            <th>Student</th>
            {m.subjects.map((s) => (
              <th key={s.id}>
                <div>{s.name}</div>
                <div className="muted small">{s.teacherName}</div>
                <Badge status={s.status} />
                {onReturn && s.status === "SUBMITTED" && (
                  <div><button className="link" onClick={() => onReturn(s)}>Return to {s.name} teacher</button></div>
                )}
              </th>
            ))}
            <th>Average</th>
          </tr>
        </thead>
        <tbody>
          {m.students.map((st) => (
            <tr key={st.id}>
              <td>{st.name}<div className="muted small">{st.admissionNo}</div></td>
              {m.subjects.map((s) => {
                const c = st.cells[s.id];
                return (
                  <td key={s.id}>
                    {onAdjust && c.status === "SUBMITTED" ? (
                      <input type="number" className="score-input" aria-label={`${st.name} ${s.name} score`}
                        defaultValue={c.score ?? ""}
                        onBlur={(e) => { if (e.target.value !== "" && Number(e.target.value) !== c.score) onAdjust(c.resultId, e.target.value); }} />
                    ) : (
                      c.score ?? "—"
                    )}
                    {c.grade && <span className="grade">{c.grade}</span>}
                  </td>
                );
              })}
              <td>{st.average ?? "—"}</td>
            </tr>
          ))}
          {m.students.length === 0 && <tr><td colSpan={m.subjects.length + 2} className="muted">This class has no active students.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
