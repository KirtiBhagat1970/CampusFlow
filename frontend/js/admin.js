
/* Admin dashboard */
(function () {
    // Get common functions from common.js
    const { esc, api, pill, dt, rel } = CF;

    const me = CF.user();

    let roleFilter = "";
    // Create semester dropdown options (1 to 8)
    const semOptions = (sel) => {
        return [1, 2, 3, 4, 5, 6, 7, 8]
            .map((i) =>
                `<option value="${i}" ${i === sel ? "selected" : ""}>
                    Semester ${i}
                </option>`
            )
            .join("");
    };

    // Create teacher dropdown options
    const teacherOptions = (list, sel) => {
        return '<option value="">Unassigned</option>' +
            list.map((t) =>
                `<option value="${t.id}" ${t.id === sel ? "selected" : ""}>
                    ${esc(t.name)}
                </option>`
            ).join("");
    };

    // Replace underscores with spaces in action names
    const actionText = (a) => a.replace(/_/g, " ");

    // =====================================
    // ADD USER ACCOUNT FORM
    // =====================================

    function userForm() {
        const m = CF.modal(
            "Add account",
            `<form id="uf">
                <label for="urole">Role</label>
                <select id="urole">
                    <option value="student">Student</option>
                    <option value="teacher">Teacher</option>
                    <option value="admin">Admin</option>
                </select>
                <label for="uname">Full name</label>
                <input id="uname" required>
                <label for="uemail">Email</label>
                <input id="uemail" type="email" required>
                <label for="upass">Temporary password</label>
                <input id="upass" type="text" minlength="6" required>
                <div id="stu" class="field-row">
                    <div>
                        <label for="usem">Semester</label>
                        <select id="usem">
                            ${semOptions(1)}
                        </select>
                    </div>
                    <div>
                        <label for="uroll">Roll number</label>
                        <input id="uroll">
                    </div>
                </div>
                <div class="row" style="justify-content:flex-end;margin-top:16px">
                    <button class="btn" id="usave">
                        Create account
                    </button>
                </div>
            </form>`
        );

        // Get role dropdown
        const role = m.el.querySelector("#urole");
        // Show semester and roll number only for students
        role.onchange = () => {
            m.el.querySelector("#stu")
                .classList.toggle("hidden", role.value !== "student");
        };

        // Handle account creation
        m.el.querySelector("#uf").onsubmit = (e) => {
            e.preventDefault();
            CF.busy(m.el.querySelector("#usave"), async () => {
                // Get input values
                const q = (s) => m.el.querySelector(s).value;
                // Send account details to backend
                await api("/admin/users", {
                    json: {
                        role: q("#urole"),
                        name: q("#uname"),
                        email: q("#uemail"),
                        password: q("#upass"),

                        semester: q("#urole") === "student"
                            ? +q("#usem")
                            : null,

                        roll_no: q("#uroll")
                    }
                });
                m.close();
                CF.toast("Account created", "ok");
                CF.refresh();
            });
        };
    }

    // =====================================
    // ADD OR EDIT SUBJECT FORM
    // =====================================

    async function subjectForm(existing) {
        // Get teacher list from backend
        const teachers = await api("/admin/users?role=teacher");
        const s = existing || {};
        const m = CF.modal(
            existing ? "Edit subject" : "Add subject",
            `<form id="sf">
                <label for="sname">Subject name</label>
                <input id="sname" value="${esc(s.name || "")}" required>
                <div class="field-row">
                    <div>
                        <label for="scode">Code</label>
                        <input id="scode" value="${esc(s.code || "")}">
                    </div>
                    <div>
                        <label for="ssem">Semester</label>
                        <select id="ssem">
                            ${semOptions(s.semester || 1)}
                        </select>
                    </div>
                </div>
                <label for="steach">Teacher</label>
                <select id="steach">
                    ${teacherOptions(teachers, s.teacher_id)}
                </select>
                <div class="row" style="justify-content:flex-end;margin-top:16px">
                    <button class="btn" id="ssave">
                        Save subject
                    </button>
                </div>
            </form>`
        );
        // Handle subject form submission
        m.el.querySelector("#sf").onsubmit = (e) => {
            e.preventDefault();
            CF.busy(m.el.querySelector("#ssave"), async () => {
                const q = (x) => m.el.querySelector(x).value;
                const t = q("#steach");
                // Update existing subject
                if (existing) {
                    await api("/admin/subjects/" + s.id, {
                        method: "PATCH",
                        json: {
                            name: q("#sname"),
                            code: q("#scode"),
                            semester: +q("#ssem"),
                            teacher_id: t || null,
                            unassign: !t
                        }
                    });
                }
                // Create new subject
                else {
                    await api("/admin/subjects", {
                        json: {
                            name: q("#sname"),
                            code: q("#scode"),
                            semester: +q("#ssem"),
                            teacher_id: t || null
                        }
                    });
                }
                m.close();
                CF.toast("Subject saved", "ok");
                CF.refresh();
            });
        };
    }
    // =====================================
    // COMMON TABLE FUNCTION
    // =====================================

    const table = (head, rows, empty) => {
        return `
            <div class="tablewrap">
                <table>
                    <thead>
                        <tr>
                            ${head.map((h) => `<th>${h}</th>`).join("")}
                        </tr>
                    </thead>
                    <tbody>
                        ${rows.join("") ||
                            `<tr>
                                <td colspan="${head.length}" class="empty">
                                    ${empty}
                                </td>
                            </tr>`
                        }
                    </tbody>
                </table>
            </div>
        `;
    };

    // =====================================
    // ADMIN DASHBOARD VIEWS
    // =====================================

    const views = {


        // =================================
        // 1. DASHBOARD OVERVIEW
        // =================================

        async dashboard(el) {

            const d = await api("/admin/dashboard");

            const c = d.counts;


            // Prepare submission data for last 7 days
            const days = Object.entries(d.submissions_per_day)

                .map(([k, v]) => ({

                    label: new Date(k + "T00:00")
                        .toLocaleDateString([], {
                            weekday: "short"
                        }),

                    value: v

                }));


            // Display dashboard information
            el.innerHTML = `
                <div class="row spread" style="margin-bottom:16px">
                    <p class="muted" style="margin:0">
                        Live view of everything happening on campus.
                    </p>
                    <button class="btn ghost" id="auto">
                        Send reminders now
                    </button>
                </div>
                <!-- Total counts -->
                <div class="grid g4">
                    <div class="card stat">
                        <b>${c.students}</b>
                        <span>students</span>
                    </div>
                    <div class="card stat">
                        <b>${c.teachers}</b>
                        <span>teachers</span>
                    </div>
                    <div class="card stat">
                        <b>${c.subjects}</b>
                        <span>subjects</span>
                    </div>
                    <div class="card stat">
                        <b>${c.assignments}</b>
                        <span>
                            assignments · ${c.submissions} submissions
                        </span>
                    </div>
                </div>
                <!-- Charts and attendance -->
                <div class="grid g3" style="margin-top:16px">
                    <div class="card">
                        <h3>Submissions, last 7 days</h3>
                        ${CF.vbars(days)}
                    </div>
                    <div class="card">
                        <h3>Timeliness</h3>
                        ${CF.donut([
                            {
                                label: "On time",
                                value: d.submission_mix.on_time,
                                color: "#2A9461"
                            },
                            {
                                label: "Late",
                                value: d.submission_mix.late,
                                color: "#F5A524"
                            }

                        ], "Timeliness")}
                    </div>
                    <div class="card row">
                        ${CF.ring(d.attendance_percent)}
                        <div class="stat">
                            <b style="font-size:18px">Attendance</b>
                            <span>campus-wide</span>
                        </div>
                    </div>
                </div>
                <!-- Exam performance and recent activity -->
                <div class="grid g2" style="margin-top:16px">

                    <div class="card">

                        <h3>Average exam result by subject</h3>

                        ${d.performance.length

                            ? CF.hbars(
                                d.performance.map((p) => ({

                                    label: p.name + " (Sem " + p.semester + ")",

                                    value: p.average_percent

                                })),
                                "%"
                            )

                            : '<div class="empty">No subjects yet</div>'
                        }

                        <p class="small muted">
                            ${c.results_declared} of ${c.exams}
                            exams have declared results.
                        </p>

                    </div>


                    <div class="card">

                        <h3>Recent activity</h3>

                        <div class="list">

                            ${d.activity.slice(0, 8).map((a) => `

                                <div>

                                    <b>${esc(a.actor_name)}</b>

                                    <span class="muted">
                                        ${actionText(esc(a.action))}
                                    </span>

                                    ${a.detail ? ": " + esc(a.detail) : ""}

                                    <div class="small muted">
                                        ${rel(a.created_at)}
                                    </div>

                                </div>

                            `).join("") ||

                                '<div class="empty">No activity yet</div>'
                            }

                        </div>

                    </div>

                </div>

            `;


            // Send automatic reminders
            el.querySelector("#auto").onclick = (e) => {

                CF.busy(e.currentTarget, async () => {

                    const r = await api("/admin/automation/run", {
                        method: "POST"
                    });

                    CF.toast(
                        `${r.reminders} reminder(s) and ${r.overdue_notices} overdue notice(s) sent`,
                        "ok"
                    );

                });
            };

        },



        // =================================
        // 2. USER MANAGEMENT
        // =================================

        async users(el) {

            // Get users according to selected role
            const rows = await api(
                "/admin/users" +
                (roleFilter ? "?role=" + roleFilter : "")
            );


            el.innerHTML = `

                <div class="row spread" style="margin-bottom:16px">

                    <div class="tabs">

                        ${[
                            ["", "All"],
                            ["student", "Students"],
                            ["teacher", "Teachers"],
                            ["admin", "Admins"]

                        ].map(([k, l]) => `

                            <button
                                data-f="${k}"
                                class="${roleFilter === k ? "on" : ""}">

                                ${l}

                            </button>

                        `).join("")}

                    </div>


                    <button class="btn" id="add">
                        + Add account
                    </button>

                </div>


                <div class="card">

                    ${table(

                        ["Name", "Email", "Role", "Details", "Status", ""],

                        rows.map((u) => `

                            <tr>

                                <td>
                                    <b>${esc(u.name)}</b>
                                </td>

                                <td>${esc(u.email)}</td>

                                <td style="text-transform:capitalize">
                                    ${u.role}
                                </td>

                                <td>

                                    ${u.role === "student"

                                        ? `Sem ${u.semester} ·
                                           ${esc(u.roll_no) || "no roll no."} ·
                                           ${u.points || 0} pts`

                                        : "—"
                                    }

                                </td>

                                <td>

                                    ${u.active === false

                                        ? pill("closed", "Deactivated")

                                        : pill("submitted", "Active")
                                    }

                                </td>

                                <td class="right" style="white-space:nowrap">

                                    ${u.id === me.id

                                        ? '<span class="muted small">You</span>'

                                        : `

                                            ${u.role === "student"

                                                ? `<button class="btn sm ghost"
                                                    data-promote="${u.id}"
                                                    data-sem="${u.semester}">
                                                    Semester
                                                   </button> `

                                                : ""
                                            }

                                            <button class="btn sm ghost"
                                                data-pw="${u.id}">
                                                Reset password
                                            </button>

                                            <button class="btn sm ghost"
                                                data-act="${u.id}"
                                                data-on="${u.active === false ? 1 : 0}">

                                                ${u.active === false
                                                    ? "Activate"
                                                    : "Deactivate"
                                                }

                                            </button>

                                            <button class="btn sm ghost"
                                                data-del="${u.id}"
                                                data-n="${esc(u.name)}">

                                                Delete

                                            </button>

                                        `
                                    }

                                </td>

                            </tr>

                        `),

                        "No accounts"

                    )}

                </div>

            `;


            // Add new account
            el.querySelector("#add").onclick = userForm;


            // Filter users by role
            CF.on(el, "click", "[data-f]", (t) => {

                roleFilter = t.dataset.f;

                CF.refresh();

            });


            // Activate or deactivate account
            CF.on(el, "click", "[data-act]", (t) =>

                CF.busy(t, async () => {

                    await api("/admin/users/" + t.dataset.act, {

                        method: "PATCH",

                        json: {
                            active: t.dataset.on === "1"
                        }

                    });

                    CF.refresh();

                })

            );


            // Delete user account
            CF.on(el, "click", "[data-del]", async (t) => {

                if (await CF.confirm(

                    `Delete ${t.dataset.n}? Their submissions, attendance, marks and rewards are removed too.`,

                    "Delete account"

                )) {

                    CF.busy(t, async () => {

                        await api("/admin/users/" + t.dataset.del, {

                            method: "DELETE"

                        });

                        CF.toast("Account deleted", "ok");

                        CF.refresh();

                    });

                }

            });


            // Reset user password
            CF.on(el, "click", "[data-pw]", (t) => {

                const m = CF.modal(

                    "Reset password",

                    `<form id="pf">

                        <label for="np">New password</label>

                        <input id="np" minlength="6" required>

                        <div class="row" style="justify-content:flex-end;margin-top:14px">

                            <button class="btn">
                                Set password
                            </button>

                        </div>

                    </form>`

                );


                m.el.querySelector("#pf").onsubmit = (e) => {

                    e.preventDefault();

                    CF.busy(null, async () => {

                        await api("/admin/users/" + t.dataset.pw, {

                            method: "PATCH",

                            json: {
                                password: m.el.querySelector("#np").value
                            }

                        });

                        m.close();

                        CF.toast("Password changed", "ok");

                    });
                };

            });


            // Change student semester
            CF.on(el, "click", "[data-promote]", (t) => {

                const m = CF.modal(

                    "Change semester",

                    `<form id="sf">

                        <label for="sem">Semester</label>

                        <select id="sem">
                            ${semOptions(+t.dataset.sem)}
                        </select>

                        <p class="small muted">
                            The student will see the new semester's subjects.
                            Earlier submissions stay in their history.
                        </p>

                        <div class="row" style="justify-content:flex-end">

                            <button class="btn">
                                Save
                            </button>

                        </div>

                    </form>`

                );


                m.el.querySelector("#sf").onsubmit = (e) => {

                    e.preventDefault();

                    CF.busy(null, async () => {

                        await api("/admin/users/" + t.dataset.promote, {

                            method: "PATCH",

                            json: {
                                semester: +m.el.querySelector("#sem").value
                            }

                        });

                        m.close();

                        CF.refresh();

                    });

                };

            });

        },



        // =================================
        // 3. SUBJECT MANAGEMENT
        // =================================

        async subjects(el) {

            const rows = await api("/admin/subjects");


            el.innerHTML = `

                <div class="row spread" style="margin-bottom:16px">

                    <p class="muted" style="margin:0">

                        Subjects belong to a semester.
                        Students of that semester receive its work automatically.

                    </p>

                    <button class="btn" id="add">
                        + Add subject
                    </button>

                </div>


                <div class="card">

                    ${table(

                        ["Subject", "Code", "Semester", "Teacher", "Students", ""],

                        rows.map((s) => `

                            <tr>

                                <td>
                                    <b>${esc(s.name)}</b>
                                </td>

                                <td>${esc(s.code) || "—"}</td>

                                <td>${s.semester}</td>

                                <td>

                                    ${s.teacher_id

                                        ? esc(s.teacher_name)

                                        : '<span style="color:var(--coral)">Unassigned</span>'
                                    }

                                </td>

                                <td>${s.students}</td>

                                <td class="right" style="white-space:nowrap">

                                    <button class="btn sm ghost"
                                        data-edit="${s.id}">

                                        Edit / assign

                                    </button>

                                    <button class="btn sm ghost"
                                        data-del="${s.id}"
                                        data-n="${esc(s.name)}">

                                        Delete

                                    </button>

                                </td>

                            </tr>

                        `),

                        "No subjects yet"

                    )}

                </div>

            `;


            // Add new subject
            el.querySelector("#add").onclick = () => subjectForm();


            // Edit existing subject
            CF.on(el, "click", "[data-edit]", (t) => {

                subjectForm(
                    rows.find((r) => r.id === t.dataset.edit)
                );

            });


            // Delete subject
            CF.on(el, "click", "[data-del]", async (t) => {

                if (await CF.confirm(

                    `Delete ${t.dataset.n} with its assignments, exams, attendance and marks?`,

                    "Delete subject"

                )) {

                    CF.busy(t, async () => {

                        await api("/admin/subjects/" + t.dataset.del, {

                            method: "DELETE"

                        });

                        CF.refresh();

                    });

                }

            });

        },



        // =================================
        // 4. ASSIGNMENT MANAGEMENT
        // =================================

        async assignments(el) {

            const rows = await api("/admin/assignments");


            el.innerHTML = `

                <div class="card">

                    ${table(

                        ["Assignment", "Teacher", "Deadline", "Status", "Submitted", ""],

                        rows.map((a) => `

                            <tr>

                                <td>

                                    <b>${esc(a.title)}</b>

                                    <div class="small muted">
                                        ${esc(a.subject_name)} · Sem ${a.semester}
                                    </div>

                                </td>

                                <td>${esc(a.teacher_name)}</td>

                                <td>${dt(a.due_at)}</td>

                                <td>

                                    ${a.status === "closed"

                                        ? pill("closed", "Closed")

                                        : a.overdue

                                            ? pill("overdue", "Past deadline")

                                            : pill("pending", "Open")
                                    }

                                </td>

                                <td>

                                    ${a.submitted}/${a.students}

                                    <div class="small muted">
                                        ${a.late} late · ${a.graded} graded
                                    </div>

                                </td>

                                <td class="right">

                                    <button class="btn sm ghost"
                                        data-del="${a.id}">

                                        Delete

                                    </button>

                                </td>

                            </tr>

                        `),

                        "No assignments yet"

                    )}

                </div>

            `;


            // Delete assignment
            CF.on(el, "click", "[data-del]", async (t) => {

                if (await CF.confirm(

                    "Delete this assignment and its submissions?",

                    "Delete"

                )) {

                    CF.busy(t, async () => {

                        await api("/admin/assignments/" + t.dataset.del, {

                            method: "DELETE"

                        });

                        CF.refresh();

                    });

                }

            });

        },



        // =================================
        // 5. SUBMISSION MANAGEMENT
        // =================================

        async submissions(el) {

            const rows = await api("/admin/submissions");


            el.innerHTML = `

                <div class="card">

                    <p class="muted small">
                        Latest 200 submissions.
                    </p>

                    ${table(

                        ["Student", "Assignment", "Subject", "Submitted", "Status", "Marks"],

                        rows.map((s) => `

                            <tr>

                                <td>${esc(s.student_name)}</td>

                                <td>${esc(s.assignment_title)}</td>

                                <td>${esc(s.subject_name)}</td>

                                <td>

                                    ${dt(s.submitted_at)}

                                    ${s.attempts > 1

                                        ? `<div class="small muted">
                                            ${s.attempts} attempts
                                           </div>`

                                        : ""
                                    }

                                </td>

                                <td>

                                    ${pill(

                                        s.status === "graded"
                                            ? "graded"
                                            : s.on_time
                                                ? "submitted"
                                                : "late",

                                        s.status === "graded"
                                            ? "Graded"
                                            : s.on_time
                                                ? "On time"
                                                : "Late"

                                    )}

                                </td>

                                <td>
                                    ${s.marks == null ? "—" : s.marks}
                                </td>

                            </tr>

                        `),

                        "Nothing submitted yet"

                    )}

                </div>

            `;

        },



        // =================================
        // 6. ATTENDANCE MANAGEMENT
        // =================================

        async attendance(el) {

            const rows = await api("/admin/attendance");


            el.innerHTML = `

                <div class="card">

                    ${table(

                        [
                            "Subject",
                            "Semester",
                            "Classes held",
                            "Attendance",
                            "Students below 75%"
                        ],

                        rows.map((r) => `

                            <tr>

                                <td>
                                    <b>${esc(r.subject_name)}</b>
                                </td>

                                <td>${r.semester}</td>

                                <td>${r.classes_held}</td>

                                <td style="width:30%">

                                    ${r.percent == null

                                        ? '<span class="muted">No data</span>'

                                        : `

                                            <div class="row" style="flex-wrap:nowrap">

                                                <div class="bar ${r.percent < 75 ? "warn" : "ok"}"
                                                    style="flex:1">

                                                    <i style="width:${r.percent}%"></i>

                                                </div>

                                                <b>${r.percent}%</b>

                                            </div>

                                        `
                                    }

                                </td>

                                <td>

                                    ${r.students_below_minimum

                                        ? `<b style="color:var(--coral)">
                                            ${r.students_below_minimum}
                                           </b>`

                                        : "0"
                                    }

                                </td>

                            </tr>

                        `),

                        "No subjects yet"

                    )}

                </div>

            `;

        },



        // =================================
        // 7. PERFORMANCE MANAGEMENT
        // =================================

        async performance(el) {

            const d = await api("/admin/performance");


            el.innerHTML = `

                <!-- Performance by subject -->

                <div class="card">

                    <h3>By subject</h3>

                    <p class="muted small">
                        Exam averages use declared results only.
                    </p>

                    ${table(

                        [
                            "Subject",
                            "Teacher",
                            "Avg. result",
                            "Attendance",
                            "On-time submissions"
                        ],

                        d.subjects.map((s) => `

                            <tr>

                                <td>

                                    <b>${esc(s.name)}</b>

                                    <div class="small muted">
                                        Sem ${s.semester}
                                    </div>

                                </td>

                                <td>${esc(s.teacher)}</td>

                                <td>${CF.pct(s.average_percent)}</td>

                                <td>${CF.pct(s.attendance_percent)}</td>

                                <td>${CF.pct(s.submission_rate)}</td>

                            </tr>

                        `),

                        "No subjects"

                    )}

                </div>


                <!-- Performance by student -->

                <div class="card" style="margin-top:16px">

                    <h3>By student</h3>

                    ${table(

                        [
                            "Student",
                            "Semester",
                            "Avg. result",
                            "Attendance",
                            "On-time rate",
                            "Points"
                        ],

                        d.students.map((s) => `

                            <tr>

                                <td>

                                    <b>${esc(s.name)}</b>

                                    <div class="small muted">
                                        ${esc(s.roll_no)}
                                    </div>

                                </td>

                                <td>${s.semester}</td>

                                <td>${CF.pct(s.average_percent)}</td>

                                <td>

                                    ${s.attendance_percent != null &&
                                        s.attendance_percent < 75

                                        ? `<b style="color:var(--coral)">
                                            ${s.attendance_percent}%
                                           </b>`

                                        : CF.pct(s.attendance_percent)
                                    }

                                </td>

                                <td>${CF.pct(s.on_time_rate)}</td>

                                <td>${s.points}</td>

                            </tr>

                        `),

                        "No students"

                    )}

                </div>

            `;

        },



        // =================================
        // 8. ANNOUNCEMENT MANAGEMENT
        // =================================

        async announcements(el) {

            // Get announcements and subjects together
            const [rows, subs] = await Promise.all([

                api("/admin/announcements"),

                api("/admin/subjects")

            ]);


            el.innerHTML = `

                <div class="grid split">


                    <!-- Previously posted announcements -->

                    <div class="card">

                        <h3>Posted announcements</h3>

                        <div class="list">

                            ${rows.map((a) => `

                                <div>

                                    <b>${esc(a.title)}</b>

                                    ${pill(

                                        "medium",

                                        a.audience === "all"

                                            ? "Everyone"

                                            : a.audience === "semester"

                                                ? "Semester " + a.semester

                                                : a.subject_name

                                    )}

                                    <div style="white-space:pre-wrap">
                                        ${esc(a.body)}
                                    </div>

                                    <div class="small muted">
                                        ${esc(a.author_name)} · ${dt(a.created_at)}
                                    </div>

                                </div>

                            `).join("") ||

                                '<div class="empty">None yet</div>'
                            }

                        </div>

                    </div>


                    <!-- New announcement form -->

                    <div class="card" style="align-self:start">

                        <h3>New announcement</h3>

                        <form id="nf">

                            <label for="aud">Audience</label>

                            <select id="aud">

                                <option value="all">All students</option>

                                <option value="semester">One semester</option>

                                <option value="subject">One subject</option>

                            </select>


                            <!-- Semester selection -->

                            <div id="semw" class="hidden">

                                <label for="asem">Semester</label>

                                <select id="asem">
                                    ${semOptions(1)}
                                </select>

                            </div>


                            <!-- Subject selection -->

                            <div id="subw" class="hidden">

                                <label for="asub">Subject</label>

                                <select id="asub">

                                    ${subs.map((s) => `

                                        <option value="${s.id}">
                                            ${esc(s.name)} (Sem ${s.semester})
                                        </option>

                                    `).join("")}

                                </select>

                            </div>


                            <label for="nt">Title</label>
                            <input id="nt" required>


                            <label for="nb">Message</label>
                            <textarea id="nb" required></textarea>


                            <button class="btn" id="send"
                                style="margin-top:14px">

                                Post announcement

                            </button>

                        </form>

                    </div>

                </div>

            `;


            // Get audience dropdown
            const aud = el.querySelector("#aud");


            // Show semester or subject field according to audience
            aud.onchange = () => {

                el.querySelector("#semw")
                    .classList.toggle("hidden", aud.value !== "semester");

                el.querySelector("#subw")
                    .classList.toggle("hidden", aud.value !== "subject");

            };


            // Submit new announcement
            el.querySelector("#nf").onsubmit = (e) => {

                e.preventDefault();

                CF.busy(el.querySelector("#send"), async () => {

                    await api("/admin/announcements", {

                        json: {

                            audience: aud.value,

                            semester: aud.value === "semester"
                                ? +el.querySelector("#asem").value
                                : null,

                            subject_id: aud.value === "subject"
                                ? el.querySelector("#asub").value
                                : null,

                            title: el.querySelector("#nt").value,

                            body: el.querySelector("#nb").value

                        }

                    });


                    CF.toast("Announcement posted", "ok");

                    CF.refresh();

                });

            };

        },



        // =================================
        // 9. ACTIVITY LOG
        // =================================

        async activity(el) {

            const rows = await api("/admin/activity");


            el.innerHTML = `

                <div class="card">

                    <p class="muted small">
                        The latest 150 events across the platform.
                    </p>

                    ${table(

                        ["When", "Who", "Role", "Action", "Details"],

                        rows.map((a) => `

                            <tr>

                                <td class="small">
                                    ${dt(a.created_at)}
                                </td>

                                <td>
                                    ${esc(a.actor_name)}
                                </td>

                                <td style="text-transform:capitalize">
                                    ${esc(a.actor_role)}
                                </td>

                                <td>
                                    ${actionText(esc(a.action))}
                                </td>

                                <td class="small">
                                    ${esc(a.detail)}
                                </td>

                            </tr>

                        `),

                        "No activity yet"

                    )}

                </div>

            `;

        }

    };



    // =====================================
    // START ADMIN DASHBOARD
    // =====================================

    CF.boot({

        role: "admin",

        views,

        // Admin dashboard navigation menu
        nav: [

            {
                id: "dashboard",
                label: "Overview",
                icon: "home"
            },

            {
                id: "users",
                label: "Accounts",
                icon: "users"
            },

            {
                id: "subjects",
                label: "Subjects",
                icon: "layers"
            },

            {
                id: "assignments",
                label: "Assignments",
                icon: "task"
            },

            {
                id: "submissions",
                label: "Submissions",
                icon: "list"
            },

            {
                id: "attendance",
                label: "Attendance",
                icon: "cal"
            },

            {
                id: "performance",
                label: "Performance",
                icon: "chart"
            },

            {
                id: "announcements",
                label: "Announcements",
                icon: "chat"
            },

            {
                id: "activity",
                label: "Activity log",
                icon: "pulse"
            }

        ]

    });

})();
