/* Student dashboard */
(function () {
  const { esc, api, pill, dt, rel, day } = CF;
  const me = CF.user();
  let filter = "all";

  const prio = (a) => a.priority === "done" ? "" : pill(a.priority, a.priority === "urgent" ? "Urgent" : a.priority + " priority");

  function assignmentRow(a, withButton) {
    const sub = a.submission;
    return `<div class="prio ${a.priority}">
      <div class="row spread">
        <div>
          <b>${esc(a.title)}</b>
          <div class="small muted">${esc(a.subject_name)} · due ${dt(a.due_at)} (${rel(a.due_at)})</div>
        </div>
        <div class="row">
          ${prio(a)}
          ${pill(a.graded ? "graded" : a.state, a.graded ? "Graded " + sub.marks + "/" + a.max_marks : CF.stateLabel[a.state])}
        </div>
      </div>
      ${withButton ? `<div class="row" style="margin-top:8px">
        <button class="btn sm ${sub ? "ghost" : ""}" data-open="${a.id}">
          ${a.state === "missed" ? "View" : sub ? (a.graded ? "View feedback" : "View / resubmit") : "Submit"}
        </button>
      </div>` : ""}
    </div>`;
  }

  async function openAssignment(id) {
    const list = await api("/student/assignments");
    const a = list.find((x) => x.id === id);
    if (!a) return;

    const sub = a.submission;
    const locked = a.state === "missed" || a.graded;

    const m = CF.modal(a.title, `
      <p class="small muted">${esc(a.subject_name)} · ${a.max_marks} marks · due ${dt(a.due_at)} (${rel(a.due_at)})</p>
      <p style="white-space:pre-wrap">${esc(a.description) || "<span class='muted'>No description.</span>"}</p>
      ${sub && sub.status === "graded" ? `
        <div class="card" style="background:var(--moss-soft)">
          <b>Marks: ${sub.marks}/${a.max_marks}</b>
          <div>${esc(sub.feedback) || "No written feedback."}</div>
        </div>` : ""}
      ${sub ? `
        <p class="small muted">
          Last submitted ${dt(sub.updated_at || sub.submitted_at)} · ${sub.history.length} attempt(s)${sub.on_time ? "" : " · submitted late"}
        </p>` : ""}
      ${locked ? "" : `
        <form id="sf">
          <label for="stext">Your answer</label>
          <textarea id="stext">${esc(sub ? sub.text : "")}</textarea>
          <label for="sfile">Attach a file (optional, up to 10 MB)</label>
          <input id="sfile" type="file">
          ${a.state === "overdue" ? '<p class="small" style="color:var(--coral)">The deadline has passed. You can still submit, but late work earns no points.</p>' : ""}
          <div class="row" style="justify-content:flex-end;margin-top:14px">
            <button class="btn" id="ssend">${sub ? "Resubmit" : "Submit assignment"}</button>
          </div>
        </form>`}
    `);

    const form = m.el.querySelector("#sf");
    if (!form) return;

    form.onsubmit = (e) => {
      e.preventDefault();

      CF.busy(m.el.querySelector("#ssend"), async () => {
        const fd = new FormData();
        fd.append("text", m.el.querySelector("#stext").value);

        const f = m.el.querySelector("#sfile").files[0];
        if (f) fd.append("file", f);

        const r = await api("/student/assignments/" + id + "/submit", { form: fd });

        m.close();
        CF.notify();

        if (r.rewards.length) {
          CF.rewardPopup(r.rewards, "Submitted on time!");
        } else {
          CF.toast(
            r.on_time ? "Submission saved" : "Submitted late. No points this time, but it is on record.",
            r.on_time ? "ok" : ""
          );
        }

        CF.refresh();
      });
    };
  }

  const views = {
    async dashboard(el) {
      const d = await api("/student/dashboard");
      const c = d.counts;

      el.innerHTML = `
        <div class="grid g4">
          <div class="card stat">
            <b>${c.pending + c.overdue}</b>
            <span>to do${c.overdue ? ` · <span style="color:var(--coral)">${c.overdue} overdue</span>` : ""}</span>
          </div>
          <div class="card row">
            ${CF.ring(d.completion)}
            <div class="stat">
              <b style="font-size:18px">Completed</b>
              <span>${c.submitted + c.late} of ${d.total_assignments} assignments</span>
            </div>
          </div>
          <div class="card row">
            ${CF.ring(d.attendance_percent)}
            <div class="stat">
              <b style="font-size:18px">Attendance</b>
              <span>${d.attendance_percent != null && d.attendance_percent < 75 ? "Below the 75% minimum" : "Overall"}</span>
            </div>
          </div>
          <div class="card level">
            <div class="row spread">
              <div class="stat">
                <b>${d.points}</b>
                <span style="color:#C9D8E6">points · level ${d.level}</span>
              </div>
              <span style="font-size:34px">🏅</span>
            </div>
            <div class="bar" style="margin-top:12px">
              <i style="width:${d.level_progress}%"></i>
            </div>
            <div class="small" style="margin-top:6px;color:#C9D8E6">${d.badge_count} badge(s) earned</div>
          </div>
        </div>
        <div class="grid split" style="margin-top:16px">
          <div class="grid">
            <div class="card">
              <h3>Your priorities</h3>
              <div class="list">
                ${d.priorities.length ? d.priorities.map((a) => assignmentRow(a, true)).join("") : '<div class="empty">Nothing pending. Enjoy the breathing room.</div>'}
              </div>
            </div>
            <div class="card">
              <h3>Attendance by subject</h3>
              ${d.attendance.length ? CF.hbars(d.attendance.map((a) => ({ label: a.subject_name, value: a.percent })), "%") : '<div class="empty">No subjects yet</div>'}
            </div>
          </div>
          <div class="grid" style="align-content:start">
            <div class="card">
              <h3>Assignment status</h3>
              ${CF.donut([
                { label: "Submitted on time", value: c.submitted, color: "#2A9461" },
                { label: "Submitted late", value: c.late, color: "#F5A524" },
                { label: "Pending", value: c.pending, color: "#0A7F8F" },
                { label: "Overdue", value: c.overdue, color: "#D6455D" },
                { label: "Missed", value: c.missed, color: "#8FA6BA" }
              ].filter((i) => i.value), "Assignment status")}
            </div>
            <div class="card">
              <h3>Upcoming exams</h3>
              <div class="list">
                ${d.upcoming_exams.length ? d.upcoming_exams.map((e) => `
                  <div>
                    <b>${esc(e.subject_name)}</b> · ${esc(e.title)}
                    <div class="small muted">${day(e.date)} · ${e.start_time}–${e.end_time}${e.room ? " · " + esc(e.room) : ""}</div>
                  </div>`).join("") : '<div class="empty">No exams scheduled</div>'}
              </div>
            </div>
            <div class="card">
              <h3>Announcements</h3>
              <div class="list">
                ${d.announcements.length ? d.announcements.map((a) => `
                  <div>
                    <b>${esc(a.title)}</b>
                    <div class="small">${esc(a.body)}</div>
                    <div class="small muted">${esc(a.author_name)} · ${rel(a.created_at)}</div>
                  </div>`).join("") : '<div class="empty">No announcements</div>'}
              </div>
            </div>
          </div>
        </div>
      `;

      CF.on(el, "click", "[data-open]", (t) => openAssignment(t.dataset.open));
    },

    async assignments(el) {
      const list = await api("/student/assignments");

      const show = list.filter((a) =>
        filter === "all" ||
        (filter === "todo" ? ["pending", "overdue"].includes(a.state) :
        filter === "done" ? ["submitted", "late"].includes(a.state) :
        a.state === filter)
      );

      el.innerHTML = `
        <div class="tabs" id="tabs">
          ${[["all", "All"], ["todo", "To do"], ["overdue", "Overdue"], ["done", "Submitted"], ["missed", "Missed"]]
            .map(([k, l]) => `<button data-f="${k}" class="${filter === k ? "on" : ""}">${l}</button>`).join("")}
        </div>
        <div class="card" style="margin-top:16px">
          <div class="list">
            ${show.length ? show.map((a) => assignmentRow(a, true)).join("") : '<div class="empty">No assignments here. Your teachers post them and they appear automatically.</div>'}
          </div>
        </div>
      `;

      CF.on(el, "click", "[data-f]", (t) => {
        filter = t.dataset.f;
        CF.refresh();
      });

      CF.on(el, "click", "[data-open]", (t) => openAssignment(t.dataset.open));
    },

    async history(el) {
      const rows = await api("/student/history");

      el.innerHTML = `
        <div class="card">
          <h3>Submission history</h3>
          <p class="muted small">Every submission you have made, newest first, including earlier attempts.</p>
          ${rows.length ? `
            <div class="hist">
              ${rows.map((s) => `
                <div>
                  <b>${esc(s.assignment_title)}</b>
                  <span class="muted small">· ${esc(s.subject_name)}</span>
                  <div class="row" style="margin:4px 0">
                    ${pill(s.status === "graded" ? "graded" : s.on_time ? "submitted" : "late", s.status === "graded" ? "Graded " + s.marks + "/" + s.max_marks : s.on_time ? "On time" : "Late")}
                    <span class="small muted">first submitted ${dt(s.submitted_at)}</span>
                  </div>
                  ${s.feedback ? `<div class="small">Feedback: ${esc(s.feedback)}</div>` : ""}
                  ${s.history.map((h, i) => `
                    <div class="small muted" style="margin:2px 0;padding:0">
                      Attempt ${i + 1} · ${dt(h.submitted_at)}${h.text ? " · " + esc(h.text.slice(0, 70)) + (h.text.length > 70 ? "…" : "") : ""}${h.file_name ? ` · <a href="#" data-file="${s.id}" data-i="${i}" data-n="${esc(h.file_name)}">${esc(h.file_name)}</a>` : ""}
                    </div>`).join("")}
                </div>`).join("")}
            </div>` : '<div class="empty">You have not submitted anything yet.</div>'}
        </div>
      `;

      CF.on(el, "click", "[data-file]", (t, e) => {
        e.preventDefault();
        CF.download("/submissions/" + t.dataset.file + "/file?attempt=" + t.dataset.i, t.dataset.n);
      });
    },

    async attendance(el) {
      const rows = await api("/student/attendance");

      el.innerHTML = `
        <div class="card">
          <h3>Attendance</h3>
          <p class="muted small">Marked by your teachers after each class. The minimum is 75%.</p>
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Present</th>
                  <th>Classes</th>
                  <th style="width:34%">Percentage</th>
                </tr>
              </thead>
              <tbody>
                ${rows.map((r) => `
                  <tr>
                    <td>${esc(r.subject_name)}</td>
                    <td>${r.present}</td>
                    <td>${r.total}</td>
                    <td>
                      ${r.percent == null ? '<span class="muted">No classes yet</span>' : `
                        <div class="row" style="flex-wrap:nowrap">
                          <div class="bar ${r.percent < 75 ? "warn" : "ok"}" style="flex:1">
                            <i style="width:${r.percent}%"></i>
                          </div>
                          <b>${r.percent}%</b>
                        </div>`}
                    </td>
                  </tr>`).join("") || '<tr><td colspan="4" class="empty">No subjects for your semester yet</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;
    },

    async exams(el) {
      const rows = await api("/student/exams");
      const today = CF.today();

      const up = rows.filter((e) => e.date >= today);
      const past = rows.filter((e) => e.date < today);

      el.innerHTML = `
        <div class="card">
          <h3>Exam timetable</h3>
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Subject</th>
                  <th>Exam</th>
                  <th>Time</th>
                  <th>Room</th>
                </tr>
              </thead>
              <tbody>
                ${up.map((e) => `
                  <tr>
                    <td>${day(e.date)}</td>
                    <td>${esc(e.subject_name)}</td>
                    <td>${esc(e.title)}</td>
                    <td>${e.start_time}–${e.end_time}</td>
                    <td>${esc(e.room) || "—"}</td>
                  </tr>`).join("") || '<tr><td colspan="5" class="empty">No upcoming exams</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
        <div class="card" style="margin-top:16px">
          <h3>Results</h3>
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Exam</th>
                  <th>Date</th>
                  <th>Marks</th>
                </tr>
              </thead>
              <tbody>
                ${past.map((e) => `
                  <tr>
                    <td>${esc(e.subject_name)}</td>
                    <td>${esc(e.title)}</td>
                    <td>${day(e.date)}</td>
                    <td>
                      ${e.marks != null ? `<b>${e.marks}/${e.max_marks}</b> (${e.percent}%)` : e.results_declared ? '<span class="muted">No marks recorded</span>' : '<span class="muted">Not declared yet</span>'}
                    </td>
                  </tr>`).join("") || '<tr><td colspan="4" class="empty">No past exams</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;
    },

    async leaderboard(el) {
      const subjects = await api("/student/leaderboard");

      if (!subjects.length) {
        el.innerHTML = '<div class="card empty">No subjects yet.</div>';
        return;
      }

      let current = subjects.find((s) => s.declared) || subjects[0];

      const draw = async () => {
        const b = await api("/student/leaderboard/" + current.id);

        el.querySelector("#board").innerHTML = !b.declared
          ? `
            <div class="empty">
              <div style="font-size:40px">🔒</div>
              <b>Rankings are not open yet</b>
              <div>The leaderboard for ${esc(b.subject.name)} appears after your teacher declares exam results.</div>
            </div>`
          : `
            <div class="tablewrap">
              <table>
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Student</th>
                    <th>Roll no.</th>
                    <th>Score</th>
                    <th>Percentage</th>
                  </tr>
                </thead>
                <tbody>
                  ${b.rows.map((r) => `
                    <tr class="${r.student_id === me.id ? "me-row" : ""}">
                      <td class="${r.rank === 1 ? "rank-1" : ""}">${["🥇", "🥈", "🥉"][r.rank - 1] || r.rank}</td>
                      <td>${esc(r.name)}${r.student_id === me.id ? " (you)" : ""}</td>
                      <td>${esc(r.roll_no)}</td>
                      <td>${r.total}/${r.out_of}</td>
                      <td><b>${r.percent}%</b></td>
                    </tr>`).join("")}
                </tbody>
              </table>
            </div>`;
      };

      el.innerHTML = `
        <div class="card">
          <h3>Subject leaderboard</h3>
          <p class="muted small">Ranked by exam results in each subject. A subject appears here once its results are declared.</p>
          <div class="tabs" id="stabs">
            ${subjects.map((s) => `
              <button data-s="${s.id}" class="${s.id === current.id ? "on" : ""}">
                ${esc(s.name)}${s.declared ? "" : " 🔒"}
              </button>`).join("")}
          </div>
          <div id="board" style="margin-top:16px"></div>
        </div>
      `;

      CF.on(el, "click", "[data-s]", (t) => {
        current = subjects.find((s) => s.id === t.dataset.s);
        CF.$$("#stabs button", el).forEach((b) => b.classList.toggle("on", b === t));
        draw();
      });

      draw();
    },

    async rewards(el) {
      const r = await api("/student/rewards");

      el.innerHTML = `
        <div class="card level">
          <div class="row spread">
            <div class="stat">
              <b>${r.points} points</b>
              <span style="color:#C9D8E6">Level ${r.level}</span>
            </div>
            <span style="font-size:48px">🏅</span>
          </div>
          <div class="bar" style="margin-top:12px">
            <i style="width:${r.level_progress}%"></i>
          </div>
          <div class="small" style="margin-top:6px;color:#C9D8E6">${100 - r.level_progress} points to level ${r.level + 1}</div>
        </div>
        <h3 style="margin-top:22px">Badges</h3>
        ${r.badges.length ? `
          <div class="grid g4">
            ${r.badges.map((b) => `
              <div class="badge-tile">
                <div class="ic">${b.icon}</div>
                <b>${esc(b.title)}</b>
                <div class="small muted">${esc(b.description)}</div>
              </div>`).join("")}
          </div>` : '<div class="card empty">Hand in work before the deadline to earn your first badge.</div>'}
        <div class="card" style="margin-top:22px">
          <h3>Points history</h3>
          <div class="list">
            ${r.history.map((h) => `
              <div class="row spread">
                <div>
                  <span style="font-size:20px">${h.icon}</span>
                  <b>${esc(h.title)}</b>
                  <div class="small muted">${esc(h.description)} · ${dt(h.created_at)}</div>
                </div>
                <b style="color:var(--moss)">${h.points ? "+" + h.points : ""}</b>
              </div>`).join("") || '<div class="empty">No rewards yet</div>'}
          </div>
        </div>
      `;
    },

    async announcements(el) {
      const rows = await api("/student/announcements");

      el.innerHTML = `
        <div class="card">
          <div class="list">
            ${rows.map((a) => `
              <div>
                <b>${esc(a.title)}</b>
                ${a.subject_name ? pill("medium", a.subject_name) : ""}
                <div style="white-space:pre-wrap">${esc(a.body)}</div>
                <div class="small muted">${esc(a.author_name)} · ${dt(a.created_at)}</div>
              </div>`).join("") || '<div class="empty">No announcements yet</div>'}
          </div>
        </div>
      `;
    },
  };

  CF.boot({
    role: "student",
    nav: [
      { id: "dashboard", label: "Dashboard", icon: "home" },
      { id: "assignments", label: "Assignments", icon: "task" },
      { id: "history", label: "Submission history", icon: "clock" },
      { id: "attendance", label: "Attendance", icon: "cal" },
      { id: "exams", label: "Exams & results", icon: "file" },
      { id: "leaderboard", label: "Leaderboard", icon: "award" },
      { id: "rewards", label: "Rewards", icon: "gift" },
      { id: "announcements", label: "Announcements", icon: "chat" }
    ],
    views,
    onReady: async () => {
      try {
        const r = await api("/student/rewards/unseen");
        if (r.length) CF.rewardPopup(r, "You earned new rewards!");
      } catch (e) {
        /* ignore */
      }
    },
  });
})();
