/* Teacher dashboard */
(function () {
  const { esc, api, pill, dt, rel, day } = CF;
  let subjectsCache = null;

  const subjects = async () => (subjectsCache = await api("/teacher/subjects"));

  const subjectOptions = (list, sel) =>
    list.map((s) => `<option value="${s.id}" ${s.id === sel ? "selected" : ""}>${esc(s.name)} (Sem ${s.semester})</option>`).join("");

  const noSubjects = '<div class="card empty">No subjects are assigned to you yet. Ask the admin to assign you a subject.</div>';

  async function assignmentForm(existing) {
    const subs = await subjects();

    if (!subs.length) {
      CF.toast("No subjects assigned to you yet", "err");
      return;
    }

    const a = existing || {};

    const m = CF.modal(
      existing ? "Edit assignment" : "New assignment",
      `<form id="af">
        ${existing ? "" : `
          <label for="asub">Subject</label>
          <select id="asub">${subjectOptions(subs)}</select>
        `}
        <label for="atitle">Title</label>
        <input id="atitle" value="${esc(a.title || "")}" required>
        <label for="adesc">Instructions</label>
        <textarea id="adesc">${esc(a.description || "")}</textarea>
        <div class="field-row">
          <div>
            <label for="adue">Deadline</label>
            <input id="adue" type="datetime-local" value="${a.due_at ? CF.isoToLocal(a.due_at) : ""}" required>
          </div>
          <div>
            <label for="amax">Maximum marks</label>
            <input id="amax" type="number" min="1" value="${a.max_marks || 10}">
          </div>
        </div>
        <div class="row" style="justify-content:flex-end;margin-top:16px">
          <button class="btn" id="asave">${existing ? "Save changes" : "Publish assignment"}</button>
        </div>
      </form>`
    );

    m.el.querySelector("#af").onsubmit = (e) => {
      e.preventDefault();

      CF.busy(m.el.querySelector("#asave"), async () => {
        const due = m.el.querySelector("#adue").value;

        if (!due) throw new Error("Choose a deadline");

        const body = {
          title: m.el.querySelector("#atitle").value,
          description: m.el.querySelector("#adesc").value,
          due_at: CF.localToIso(due),
          max_marks: +m.el.querySelector("#amax").value
        };

        if (existing) {
          await api("/teacher/assignments/" + a.id, {
            method: "PATCH",
            json: body
          });
        } else {
          await api("/teacher/assignments", {
            json: Object.assign(body, {
              subject_id: m.el.querySelector("#asub").value
            })
          });
        }

        m.close();
        CF.toast(
          existing ? "Assignment updated" : "Published. Every student in the semester has been notified.",
          "ok"
        );
        CF.refresh();
      });
    };
  }

  async function openSubmissions(id) {
    const m = CF.modal("Submissions", '<div class="empty">Loading…</div>', { wide: true });

    const draw = async () => {
      const d = await api("/teacher/assignments/" + id + "/submissions");
      const a = d.assignment;
      const done = d.rows.filter((r) => r.submission).length;

      m.el.innerHTML = `
        <p>
          <b>${esc(a.title)}</b> · ${esc(d.subject.name)} · due ${dt(a.due_at)} · ${done} of ${d.rows.length} submitted
        </p>
        <div class="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>Status</th>
                <th>Work</th>
                <th>Marks (/${a.max_marks})</th>
                <th>Feedback</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${d.rows.map((r) => {
                const s = r.submission;

                return `
                  <tr>
                    <td>
                      ${esc(r.name)}
                      <div class="small muted">${esc(r.roll_no)}</div>
                    </td>
                    <td>
                      ${pill(s && s.status === "graded" ? "graded" : r.state, s && s.status === "graded" ? "Graded" : CF.stateLabel[r.state])}
                      ${s ? `<div class="small muted">${dt(s.submitted_at)}${s.history.length > 1 ? " · " + s.history.length + " attempts" : ""}</div>` : ""}
                    </td>
                    <td style="max-width:240px">
                      ${s ? `
                        <div class="small" style="white-space:pre-wrap">
                          ${esc((s.text || "").slice(0, 160))}${(s.text || "").length > 160 ? "…" : ""}
                        </div>
                        ${s.file_name ? `<a href="#" data-file="${s.id}" data-n="${esc(s.file_name)}">${esc(s.file_name)}</a>` : ""}
                      ` : '<span class="muted">—</span>'}
                    </td>
                    ${s ? `
                      <td>
                        <input type="number" min="0" max="${a.max_marks}" step="0.5" style="width:84px" data-m="${s.id}" value="${s.marks == null ? "" : s.marks}">
                      </td>
                      <td>
                        <input data-fb="${s.id}" value="${esc(s.feedback || "")}" placeholder="Optional">
                      </td>
                      <td>
                        <button class="btn sm" data-g="${s.id}">Save</button>
                      </td>
                    ` : '<td colspan="3"></td>'}
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
      `;
    };

    await draw();

    CF.on(m.el, "click", "[data-file]", (t, e) => {
      e.preventDefault();
      CF.download("/submissions/" + t.dataset.file + "/file", t.dataset.n);
    });

    CF.on(m.el, "click", "[data-g]", (t) =>
      CF.busy(t, async () => {
        const sid = t.dataset.g;
        const marks = m.el.querySelector(`[data-m="${sid}"]`).value;

        if (marks === "") throw new Error("Enter marks first");

        await api("/teacher/submissions/" + sid + "/grade", {
          json: {
            marks: +marks,
            feedback: m.el.querySelector(`[data-fb="${sid}"]`).value
          }
        });

        CF.toast("Graded", "ok");
        await draw();
      })
    );
  }

  async function marksModal(exam) {
    const d = await api("/teacher/exams/" + exam.id + "/marks");

    const m = CF.modal(
      "Marks · " + exam.subject_name + " · " + exam.title,
      `
        <p class="small muted">
          Out of ${exam.max_marks}. Leave blank for absent. Students see marks only after you declare results.
        </p>
        <div class="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>Roll no.</th>
                <th>Marks</th>
              </tr>
            </thead>
            <tbody>
              ${d.students.map((s) => `
                <tr>
                  <td>${esc(s.name)}</td>
                  <td>${esc(s.roll_no)}</td>
                  <td>
                    <input type="number" min="0" max="${exam.max_marks}" step="0.5" style="width:100px" data-s="${s.student_id}" value="${s.marks == null ? "" : s.marks}">
                  </td>
                </tr>
              `).join("") || '<tr><td colspan="3" class="empty">No students in this semester yet</td></tr>'}
            </tbody>
          </table>
        </div>
        <div class="row" style="justify-content:flex-end;margin-top:14px">
          <button class="btn" id="msave">Save marks</button>
        </div>
      `,
      { wide: true }
    );

    m.el.querySelector("#msave").onclick = (e) =>
      CF.busy(e.currentTarget, async () => {
        const records = {};

        CF.$$("[data-s]", m.el).forEach((i) => {
          records[i.dataset.s] = i.value === "" ? null : +i.value;
        });

        const r = await api("/teacher/exams/" + exam.id + "/marks", {
          json: { records }
        });

        m.close();
        CF.toast(r.saved + " mark(s) saved", "ok");
        CF.refresh();
      });
  }

  const views = {
    async dashboard(el) {
      const d = await api("/teacher/dashboard");

      if (!d.subjects.length) {
        el.innerHTML = noSubjects;
        return;
      }

      el.innerHTML = `
        <div class="grid g4">
          <div class="card stat">
            <b>${d.subjects.length}</b>
            <span>subjects you teach</span>
          </div>
          <div class="card stat">
            <b>${d.open_count}</b>
            <span>open assignments (${d.assignment_count} total)</span>
          </div>
          <div class="card stat">
            <b style="${d.awaiting_grading ? "color:var(--sun)" : ""}">${d.awaiting_grading}</b>
            <span>submissions to grade</span>
          </div>
          <div class="card row">
            ${CF.ring(d.attendance_percent)}
            <div class="stat">
              <b style="font-size:18px">Attendance</b>
              <span>across your classes</span>
            </div>
          </div>
        </div>
        <div class="grid g2" style="margin-top:16px">
          <div class="card">
            <h3>Upcoming deadlines</h3>
            <div class="list">
              ${d.deadlines.map((a) => `
                <div>
                  <div class="row spread">
                    <div>
                      <b>${esc(a.title)}</b>
                      <div class="small muted">${esc(a.subject_name)} · ${dt(a.due_at)} (${rel(a.due_at)})</div>
                    </div>
                    <button class="btn sm ghost" data-sub="${a.id}">Open</button>
                  </div>
                  <div class="bar" style="margin-top:6px">
                    <i style="width:${a.progress}%"></i>
                  </div>
                  <div class="small muted">${a.submitted}/${a.students} submitted · ${a.late} late</div>
                </div>
              `).join("") || '<div class="empty">No open assignments</div>'}
            </div>
          </div>
          <div class="card">
            <h3>Recent submissions</h3>
            <div class="list">
              ${d.recent_submissions.map((s) => `
                <div class="row spread">
                  <div>
                    <b>${esc(s.student_name)}</b>
                    <div class="small muted">${esc(s.assignment_title)} · ${rel(s.submitted_at)}</div>
                  </div>
                  ${pill(s.status === "graded" ? "graded" : s.on_time ? "submitted" : "late", s.status === "graded" ? "Graded" : s.on_time ? "On time" : "Late")}
                </div>
              `).join("") || '<div class="empty">Nothing submitted yet</div>'}
            </div>
          </div>
        </div>
        <div class="card" style="margin-top:16px">
          <h3>Your subjects</h3>
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Code</th>
                  <th>Semester</th>
                  <th>Students</th>
                </tr>
              </thead>
              <tbody>
                ${d.subjects.map((s) => `
                  <tr>
                    <td>${esc(s.name)}</td>
                    <td>${esc(s.code) || "—"}</td>
                    <td>${s.semester}</td>
                    <td>${s.students}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;

      CF.on(el, "click", "[data-sub]", (t) => openSubmissions(t.dataset.sub));
    },

    async assignments(el) {
      const rows = await api("/teacher/assignments");

      el.innerHTML = `
        <div class="row spread" style="margin-bottom:16px">
          <p class="muted" style="margin:0">Post work once and it reaches every student in that subject's semester.</p>
          <button class="btn" id="new">+ New assignment</button>
        </div>
        <div class="card">
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Assignment</th>
                  <th>Deadline</th>
                  <th>Status</th>
                  <th style="width:22%">Submissions</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                ${rows.map((a) => `
                  <tr>
                    <td>
                      <b>${esc(a.title)}</b>
                      <div class="small muted">${esc(a.subject_name)} · Sem ${a.semester} · ${a.max_marks} marks</div>
                    </td>
                    <td>
                      ${dt(a.due_at)}
                      <div class="small muted">${rel(a.due_at)}</div>
                    </td>
                    <td>
                      ${a.status === "closed" ? pill("closed", "Closed") : a.overdue ? pill("overdue", "Past deadline") : pill("pending", "Open")}
                    </td>
                    <td>
                      <div class="bar">
                        <i style="width:${a.progress}%"></i>
                      </div>
                      <div class="small muted">${a.submitted}/${a.students} in · ${a.late} late · ${a.graded} graded</div>
                    </td>
                    <td class="right" style="white-space:nowrap">
                      <button class="btn sm" data-sub="${a.id}">Submissions</button>
                      <button class="btn sm ghost" data-edit="${a.id}">Edit</button>
                      <button class="btn sm ghost" data-toggle="${a.id}" data-st="${a.status}">${a.status === "open" ? "Close" : "Reopen"}</button>
                      <button class="btn sm ghost" data-del="${a.id}">Delete</button>
                    </td>
                  </tr>
                `).join("") || '<tr><td colspan="5" class="empty">No assignments yet. Create your first one.</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;

      el.querySelector("#new").onclick = () => assignmentForm();

      CF.on(el, "click", "[data-sub]", (t) => openSubmissions(t.dataset.sub));

      CF.on(el, "click", "[data-edit]", (t) =>
        assignmentForm(rows.find((r) => r.id === t.dataset.edit))
      );

      CF.on(el, "click", "[data-toggle]", (t) =>
        CF.busy(t, async () => {
          await api("/teacher/assignments/" + t.dataset.toggle, {
            method: "PATCH",
            json: {
              status: t.dataset.st === "open" ? "closed" : "open"
            }
          });

          CF.refresh();
        })
      );

      CF.on(el, "click", "[data-del]", async (t) => {
        if (await CF.confirm("Delete this assignment and all its submissions? This cannot be undone.", "Delete")) {
          CF.busy(t, async () => {
            await api("/teacher/assignments/" + t.dataset.del, {
              method: "DELETE"
            });

            CF.toast("Deleted", "ok");
            CF.refresh();
          });
        }
      });
    },

    async attendance(el) {
      const subs = await subjects();

      if (!subs.length) {
        el.innerHTML = noSubjects;
        return;
      }

      el.innerHTML = `
        <div class="card">
          <div class="field-row" style="max-width:640px">
            <div>
              <label for="asub">Subject</label>
              <select id="asub">${subjectOptions(subs)}</select>
            </div>
            <div>
              <label for="adate">Date</label>
              <input id="adate" type="date" max="${CF.today()}" value="${CF.today()}">
            </div>
          </div>
          <div class="row" style="margin-top:12px">
            <button class="btn" id="load">Open attendance sheet</button>
          </div>
          <div id="sheet" style="margin-top:18px"></div>
        </div>
      `;

      let rec = {};

      const load = () =>
        CF.busy(el.querySelector("#load"), async () => {
          const d = await api(
            `/teacher/attendance?subject_id=${el.querySelector("#asub").value}&date=${el.querySelector("#adate").value}`
          );

          rec = {};
          d.students.forEach((s) => {
            rec[s.student_id] = s.present == null ? true : s.present;
          });

          el.querySelector("#sheet").innerHTML = `
            <div class="row spread">
              <b>${esc(d.subject.name)} · ${day(d.date)}</b>
              <span class="small muted">${d.already_marked ? "Already marked. Saving will update it." : "Not marked yet. Everyone starts as present."}</span>
            </div>
            <div class="tablewrap">
              <table>
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Roll no.</th>
                    <th>Overall</th>
                    <th>Today</th>
                  </tr>
                </thead>
                <tbody>
                  ${d.students.map((s) => `
                    <tr>
                      <td>${esc(s.name)}</td>
                      <td>${esc(s.roll_no)}</td>
                      <td>${CF.pct(s.percent)}</td>
                      <td>
                        <div class="att-toggle" data-st="${s.student_id}">
                          <button class="p ${rec[s.student_id] ? "on" : ""}" data-v="1">Present</button>
                          <button class="a ${rec[s.student_id] ? "" : "on"}" data-v="0">Absent</button>
                        </div>
                      </td>
                    </tr>
                  `).join("") || '<tr><td colspan="4" class="empty">No students in this semester yet</td></tr>'}
                </tbody>
              </table>
            </div>
            <div class="row" style="justify-content:flex-end;margin-top:14px">
              <button class="btn ghost" id="allp">Mark all present</button>
              <button class="btn" id="save">Save attendance</button>
            </div>
          `;

          const paint = () =>
            CF.$$(".att-toggle", el).forEach((t) => {
              const v = rec[t.dataset.st];
              t.querySelector(".p").classList.toggle("on", v);
              t.querySelector(".a").classList.toggle("on", !v);
            });

          CF.on(el.querySelector("#sheet"), "click", ".att-toggle button", (b) => {
            rec[b.parentNode.dataset.st] = b.dataset.v === "1";
            paint();
          });

          el.querySelector("#allp").onclick = () => {
            Object.keys(rec).forEach((k) => {
              rec[k] = true;
            });
            paint();
          };

          el.querySelector("#save").onclick = (e) =>
            CF.busy(e.currentTarget, async () => {
              const r = await api("/teacher/attendance", {
                json: {
                  subject_id: d.subject.id,
                  date: d.date,
                  records: rec
                }
              });

              CF.toast("Attendance saved for " + r.saved + " students", "ok");
              load();
            });
        });

      el.querySelector("#load").onclick = load;
    },

    async exams(el) {
      const [rows, subs] = await Promise.all([
        api("/teacher/exams"),
        subjects()
      ]);

      el.innerHTML = `
        <div class="row spread" style="margin-bottom:16px">
          <p class="muted" style="margin:0">Publish the timetable, enter marks, then declare results. Rankings open when you declare.</p>
          <button class="btn" id="new">+ Schedule exam</button>
        </div>
        <div class="card">
          <div class="tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Exam</th>
                  <th>Date & time</th>
                  <th>Room</th>
                  <th>Marks entered</th>
                  <th>Results</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                ${rows.map((e) => `
                  <tr>
                    <td>
                      <b>${esc(e.subject_name)}</b>
                      <div class="small muted">${esc(e.title)} · ${e.max_marks} marks</div>
                    </td>
                    <td>
                      ${day(e.date)}
                      <div class="small muted">${e.start_time}–${e.end_time}</div>
                    </td>
                    <td>${esc(e.room) || "—"}</td>
                    <td>${e.marks_entered}</td>
                    <td>${e.results_declared ? pill("submitted", "Declared") : pill("pending", "Not declared")}</td>
                    <td class="right" style="white-space:nowrap">
                      <button class="btn sm" data-marks="${e.id}">Enter marks</button>
                      <button class="btn sm ${e.results_declared ? "ghost" : "sun"}" data-decl="${e.id}" data-on="${e.results_declared ? 0 : 1}">
                        ${e.results_declared ? "Withdraw" : "Declare results"}
                      </button>
                      <button class="btn sm ghost" data-del="${e.id}">Delete</button>
                    </td>
                  </tr>
                `).join("") || '<tr><td colspan="6" class="empty">No exams yet</td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      `;

      el.querySelector("#new").onclick = () => {
        if (!subs.length) {
          return CF.toast("No subjects assigned to you yet", "err");
        }

        const m = CF.modal(
          "Schedule exam",
          `
            <form id="ef">
              <label for="esub">Subject</label>
              <select id="esub">${subjectOptions(subs)}</select>
              <label for="etitle">Exam name</label>
              <input id="etitle" placeholder="Mid-Term" required>
              <div class="field-row">
                <div>
                  <label for="edate">Date</label>
                  <input id="edate" type="date" required>
                </div>
                <div>
                  <label for="eroom">Room</label>
                  <input id="eroom">
                </div>
              </div>
              <div class="field-row">
                <div>
                  <label for="es">Start</label>
                  <input id="es" type="time" required>
                </div>
                <div>
                  <label for="ee">End</label>
                  <input id="ee" type="time" required>
                </div>
              </div>
              <label for="emax">Maximum marks</label>
              <input id="emax" type="number" min="1" value="100">
              <div class="row" style="justify-content:flex-end;margin-top:16px">
                <button class="btn" id="esave">Publish timetable</button>
              </div>
            </form>
          `
        );

        m.el.querySelector("#ef").onsubmit = (e) => {
          e.preventDefault();

          CF.busy(m.el.querySelector("#esave"), async () => {
            const q = (s) => m.el.querySelector(s).value;

            await api("/teacher/exams", {
              json: {
                subject_id: q("#esub"),
                title: q("#etitle"),
                date: q("#edate"),
                start_time: q("#es"),
                end_time: q("#ee"),
                room: q("#eroom"),
                max_marks: +q("#emax")
              }
            });

            m.close();
            CF.toast("Exam published to students", "ok");
            CF.refresh();
          });
        };
      };

      CF.on(el, "click", "[data-marks]", (t) =>
        marksModal(rows.find((r) => r.id === t.dataset.marks))
      );

      CF.on(el, "click", "[data-decl]", (t) =>
        CF.busy(t, async () => {
          await api("/teacher/exams/" + t.dataset.decl + "/declare", {
            json: {
              declared: t.dataset.on === "1"
            }
          });

          CF.toast(
            t.dataset.on === "1" ? "Results declared. Leaderboard is now open." : "Results withdrawn",
            "ok"
          );

          CF.refresh();
        })
      );

      CF.on(el, "click", "[data-del]", async (t) => {
        if (await CF.confirm("Delete this exam and its marks?", "Delete")) {
          CF.busy(t, async () => {
            await api("/teacher/exams/" + t.dataset.del, {
              method: "DELETE"
            });

            CF.refresh();
          });
        }
      });
    },

    async announcements(el) {
      const [rows, subs] = await Promise.all([
        api("/teacher/announcements"),
        subjects()
      ]);

      el.innerHTML = `
        <div class="grid split">
          <div class="card">
            <h3>Posted by you</h3>
            <div class="list">
              ${rows.map((a) => `
                <div>
                  <b>${esc(a.title)}</b>
                  ${pill("medium", a.subject_name || "")}
                  <div style="white-space:pre-wrap">${esc(a.body)}</div>
                  <div class="small muted">${dt(a.created_at)}</div>
                </div>
              `).join("") || '<div class="empty">Nothing posted yet</div>'}
            </div>
          </div>
          <div class="card" style="align-self:start">
            <h3>New announcement</h3>
            ${subs.length ? `
              <form id="nf">
                <label for="nsub">Send to students of</label>
                <select id="nsub">${subjectOptions(subs)}</select>
                <label for="nt">Title</label>
                <input id="nt" required>
                <label for="nb">Message</label>
                <textarea id="nb" required></textarea>
                <button class="btn" id="nsend" style="margin-top:14px">Post announcement</button>
              </form>
            ` : "<p class='muted'>You have no subjects yet.</p>"}
          </div>
        </div>
      `;

      const f = el.querySelector("#nf");

      if (f) {
        f.onsubmit = (e) => {
          e.preventDefault();

          CF.busy(el.querySelector("#nsend"), async () => {
            await api("/teacher/announcements", {
              json: {
                subject_id: el.querySelector("#nsub").value,
                title: el.querySelector("#nt").value,
                body: el.querySelector("#nb").value
              }
            });

            CF.toast("Announcement posted", "ok");
            CF.refresh();
          });
        };
      }
    },
  };

  CF.boot({
    role: "teacher",
    views,
    nav: [
      { id: "dashboard", label: "Overview", icon: "home" },
      { id: "assignments", label: "Assignments", icon: "task" },
      { id: "attendance", label: "Attendance", icon: "cal" },
      { id: "exams", label: "Exams & marks", icon: "file" },
      { id: "announcements", label: "Announcements", icon: "chat" }
    ]
  });
})();
