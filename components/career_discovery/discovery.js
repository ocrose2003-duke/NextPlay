const views = new WeakMap();

const editorial = {
    "Strong Starting Points": ["Start with", "what you know.", "A direction close to your current preparation."],
    "Transferable Pathways": ["Put your experience", "to work.", "Build on what you’ve already done as you prepare for this work."],
    "Stretch Opportunities": ["Build toward", "what’s next.", "A direction to explore with additional experience or training."],
};

const attributeLabels = new Map(Object.entries({
    "Analyzing Data or Information": "Data analysis",
    "Assisting and Caring for Others": "Helping and caring for others",
    "Auditory Attention": "Focusing on sounds",
    "Category Flexibility": "Grouping information in different ways",
    "Coaching and Developing Others": "Coaching others",
    "Communicating with People Outside the Organization": "Communicating outside the organization",
    "Communicating with Supervisors, Peers, or Subordinates": "Workplace communication",
    "Complex Problem Solving": "Solving complex problems",
    "Controlling Machines and Processes": "Controlling machinery and processes",
    "Coordinating the Work and Activities of Others": "Coordinating others’ work",
    "Developing and Building Teams": "Team building",
    "Developing Objectives and Strategies": "Goal setting and strategy",
    "Documenting/Recording Information": "Recordkeeping",
    "Drafting, Laying Out, and Specifying Technical Devices, Parts, and Equipment": "Technical drafting and specifications",
    "Establishing and Maintaining Interpersonal Relationships": "Building and maintaining relationships",
    "Estimating the Quantifiable Characteristics of Products, Events, or Information": "Estimating quantities",
    "Evaluating Information to Determine Compliance with Standards": "Checking compliance with standards",
    "Fluency of Ideas": "Idea generation",
    "Getting Information": "Gathering information",
    "Gross Body Coordination": "Whole-body coordination",
    "Gross Body Equilibrium": "Balance",
    "Guiding, Directing, and Motivating Subordinates": "Guiding and motivating staff",
    "Identifying Objects, Actions, and Events": "Recognizing objects, actions, and events",
    "Inspecting Equipment, Structures, or Materials": "Inspecting equipment, structures, and materials",
    "Interpreting the Meaning of Information for Others": "Interpreting information",
    "Judging the Qualities of Objects, Services, or People": "Evaluating objects, services, or people",
    "Judgment and Decision Making": "Judgment and decisions",
    "Making Decisions and Solving Problems": "Decision-making and problem-solving",
    "Management of Financial Resources": "Managing finances",
    "Management of Material Resources": "Managing supplies and equipment",
    "Management of Personnel Resources": "Managing staff",
    "Monitoring and Controlling Resources": "Monitoring and controlling resources",
    "Monitoring Processes, Materials, or Surroundings": "Monitoring work and surroundings",
    "Multilimb Coordination": "Coordinating arms and legs",
    "Number Facility": "Working quickly and accurately with numbers",
    "Operating Vehicles, Mechanized Devices, or Equipment": "Operating vehicles or equipment",
    "Organizing, Planning, and Prioritizing Work": "Planning and prioritizing work",
    "Performing Administrative Activities": "Administrative work",
    "Performing for or Working Directly with the Public": "Performing for or working with the public",
    "Performing General Physical Activities": "Physical work",
    "Problem Sensitivity": "Spotting potential problems",
    "Processing Information": "Information processing",
    "Providing Consultation and Advice to Others": "Advising others",
    "Repairing and Maintaining Electronic Equipment": "Maintaining and repairing electronics",
    "Repairing and Maintaining Mechanical Equipment": "Maintaining and repairing machinery",
    "Resolving Conflicts and Negotiating with Others": "Conflict resolution and negotiation",
    "Scheduling Work and Activities": "Scheduling",
    "Social Perceptiveness": "Understanding others’ reactions",
    "Staffing Organizational Units": "Staffing",
    "Thinking Creatively": "Creative thinking",
    "Time Sharing": "Switching attention between tasks",
    "Training and Teaching Others": "Training and teaching",
    "Trunk Strength": "Core strength",
    "Updating and Using Relevant Knowledge": "Keeping job knowledge current",
    "Visual Color Discrimination": "Distinguishing colors",
    "Working with Computers": "Using computers",
}));

function escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[character]));
}

const mark = (text) => `<span aria-hidden="true" class="icon">${text}</span>`;
const button = (label, action, classes = "", icon = "", extra = "") =>
    `<button type="button" class="${classes}" data-action="${action}" ${extra}>${label}${icon && mark(icon)}</button>`;

function shell(data, content) {
    return `
        <header class="masthead">
            <div class="frame masthead-inner">
                ${data.workspaceEnabled ? `<button type="button" class="brand home-brand"
                    aria-label="NextPlay home" data-action="home">nextplay${mark("↗")}</button>` :
                    `<div class="brand" aria-label="NextPlay">nextplay${mark("↗")}</div>`}
                <div class="masthead-tools">
                    <p class="mono stage">05 / 05 <span>— Career discovery</span></p>
                    ${data.workspaceEnabled ? button("My Profile", "workspace", "text-button workspace-link", "↗") : ""}
                    ${data.profiles ? `<label class="profile-picker">
                        <span class="mono">Preview</span>
                        <select data-focus="profile" data-picker="profile" aria-label="Preview profile">
                            ${Object.entries(data.profiles).map(([key, label]) =>
                                `<option value="${escape(key)}" ${key === data.profile ? "selected" : ""}>${escape(label)}</option>`).join("")}
                        </select>
                    </label>` : ""}
                </div>
            </div>
        </header>
        <main class="frame" id="career-main">
            ${data.workspacePending ? `<div class="workspace-refresh">
                <p>Showing your last recommendations. Recent changes are saved in My Profile.</p>
                ${button("Review and refresh", "refresh", "text-button", "→")}
            </div>` : ""}
            ${content}
            <footer class="footer">
                <span>Directions to explore. Readiness reflects typical preparation.</span>
                <span class="mono">${data.profiles ? "Illustrative preview · O*NET-informed" : "O*NET-informed career discovery"}</span>
            </footer>
            ${data.reportedEducation ? `<p class="quiet education-note">Occupational data describes typical
                preparation. Verify any specific program, certificate, or license separately.</p>` : ""}
        </main>`;
}

function allowedRoles(data, filter) {
    return data.roles.filter(role => filter === "all" ||
        (filter === "interested" ? role.interested : role.group === filter));
}

function interestButton(role) {
    const symbol = role.interested ? "★" : "☆";
    return button(mark(symbol) + (role.interested ? "Interested" : "I’m interested"),
        "interested", `control ${role.interested ? "saved" : ""}`, "",
        `aria-pressed="${role.interested}"`);
}

function overview(data, state, roles, role) {
    const filters = [["all", "All directions"], ...data.groups.map(group => [group, group]),
        ["interested", "Interested"]];
    return `
        <div class="overview-heading">
            <h1 tabindex="-1" data-focus="overview-heading">Explore your field.</h1>
            ${button("Review my evidence", "review", "text-button", "←")}
        </div>
        <nav class="filters" aria-label="Filter careers">
            ${filters.map(([key, label]) => {
                const count = data.roles.filter(item => item.group === key).length;
                return button(escape(label) + (count ? ` <span aria-label="${count} displayed">· ${count}</span>` : ""),
                    "filter", "filter", "",
                    `data-value="${escape(key)}" aria-pressed="${key === state.filter}"`);
            }).join("")}
        </nav>
        ${role ? `
            <div class="overview-grid">
                <div>
                    <nav class="career-list" aria-label="Career directions">
                        ${roles.map(item => button(
                            `<span class="list-number">${String(data.roles.indexOf(item) + 1).padStart(2, "0")}</span>
                            <span>${escape(item.title)}</span>`,
                            "select", "career-row", "→",
                            `data-value="${escape(item.code)}" aria-pressed="${item.code === role.code}"`
                        )).join("")}
                    </nav>
                    ${(state.filter === "all" && data.moreGroups.length || data.moreGroups.includes(state.filter))
                        ? button("Show more directions", "more", "text-button more", "+") : ""}
                </div>
                ${preview(role)}
            </div>
        ` : `
            <div class="empty">
                <h2>${state.filter === "interested" ? "Save a direction to come back to." : "No directions in this view."}</h2>
                ${state.filter === "all" ? (data.dismissed ? "<p>Restore dismissed careers to see them again.</p>" :
                    "<p>Career directions appear when a profile has a work interest or a confirmed skill.</p>") :
                    button("See all directions", "filter", "control", "→", 'data-value="all"')}
                ${!data.profiles && !data.roles.length && !data.dismissed
                    ? button("Choose interests", "choose-interests", "control", "→") : ""}
            </div>`}
        ${data.dismissed ? `<div class="restore">${button(
            `Restore dismissed careers (${data.dismissed})`, "restore", "text-button", "↺")}</div>` : ""}`;
}

function preview(role) {
    const [lineOne, lineTwo, note] = editorial[role.group] ?? ["Explore", "what’s next.", ""];
    return `
        <section class="preview" aria-label="Career preview">
            <div class="preview-meta">
                <span class="mono">O*NET / ${escape(role.code)}</span>
                <span class="readiness">${mark("↗")} ${escape(role.group)}</span>
            </div>
            <h2 class="display reveal">${escape(lineOne)}<br>${escape(lineTwo)}</h2>
            <div class="role-intro" aria-live="polite">
                <h3>${escape(role.title)}</h3>
                <p>${escape(role.summary)}</p>
            </div>
            <div class="actions">
                ${button("Explore this direction", "details", "control primary", "→")}
                ${interestButton(role)}
            </div>
            <p class="quiet readiness-note">${escape(note)}</p>
        </section>`;
}

function sharedAttributeTags(attributes) {
    return `
        <div class="shared-ways">
            <p class="shared-ways-label">Shared ways of working</p>
            <ul class="attribute-tags" aria-label="Shared ways of working">
                ${attributes.map(name => `<li>${escape(attributeLabels.get(name) ?? name)}</li>`).join("")}
            </ul>
        </div>`;
}

function similarCareers(related) {
    if (!related.length) return "";
    return `
        <section class="detail-row similar-careers" aria-labelledby="similar-careers-heading">
            <h2 id="similar-careers-heading">Explore Similar Careers</h2>
            <div class="detail-body">
                <p class="similar-intro">One career can open the door to many others. Discover professions that draw on similar skills, abilities and ways of working, even across different industries.</p>
                <p class="similar-note">These connections reflect occupational similarities, not an assessment of your personal fit or readiness.</p>
                <ul class="similar-career-list">
                    ${related.map(item => `<li>
                        ${button(`<span class="related-career-title">${escape(item.title)}</span>`,
                            "related", "text-button related-career-link", "→",
                            `data-value="${escape(item.code)}"`)}
                        ${sharedAttributeTags(item.sharedAttributes)}
                    </li>`).join("")}
                </ul>
            </div>
        </section>`;
}

function relatedDetail(anchor, role, workspaceEnabled) {
    return `
        <div class="detail-nav">
            ${button("Back to saved career", "back-related", "text-button back", "←")}
            ${button("Back to directions", "overview", "text-button", "←")}
        </div>
        <div class="detail-header related-header">
            <div>
                <p class="mono detail-kicker">Similar career / O*NET ${escape(role.code)}</p>
                <h1 class="display detail-title reveal" tabindex="-1" data-focus="detail-heading">${escape(role.title)}</h1>
            </div>
        </div>
        <section class="detail-row">
            <h2>Occupational details</h2>
            <div class="detail-body">
                <div class="related-connection">
                    <p>Similar to <strong>${escape(anchor.title)}</strong></p>
                    ${sharedAttributeTags(role.sharedAttributes)}
                </div>
                <p class="quiet">Explore typical tasks and preparation for this occupation.</p>
                <div class="disclosure-body">${occupational(role)}</div>
                ${workspaceEnabled ? button(role.saved ? "Saved to My Profile" : "Save to My Profile",
                    "save-related", "control related-save", role.saved ? "✓" : "☆", `aria-pressed="${role.saved}"`) : ""}
            </div>
        </section>`;
}

function detail(roles, role, related, data) {
    let explorationNote = "";
    if (data.workspaceEnabled && !related.length) {
        explorationNote = !role.interested ? "Mark this career Interested to explore similar careers." :
            Object.hasOwn(data.relatedCareers, role.code) ? "No similar careers are available for this direction." :
            "Similar careers are temporarily unavailable.";
    }
    return `
        <div class="detail-nav">
            ${button("Back to directions", "overview", "text-button back", "←")}
            ${button("Review my evidence", "review", "text-button", "←")}
        </div>
        <div class="detail-header">
            <div>
                <p class="mono detail-kicker">${escape(role.group)} / O*NET ${escape(role.code)}</p>
                <h1 class="display detail-title reveal" tabindex="-1" data-focus="detail-heading">${escape(role.title)}</h1>
            </div>
            <label class="role-picker">
                <span class="sr-only">Choose a career</span>
                <select data-picker="role" data-focus="role-picker">
                    ${roles.map(item => `<option value="${escape(item.code)}" ${item.code === role.code ? "selected" : ""}>${escape(item.title)}</option>`).join("")}
                </select>
            </label>
        </div>
        <section class="detail-row">
            <h2><span>01</span> Why you could fit</h2>
            <div class="detail-body">${fit(role)}</div>
        </section>
        <section class="detail-row">
            <h2><span>02</span> What to build</h2>
            <div class="detail-body preparation">
                ${role.priority ? `<p class="lead">${escape(role.priority)}</p>` : ""}
                ${role.education ? `<p>${escape(role.education)}</p>` : ""}
                ${role.gaps.length ? `<p><strong>Foundational skills to build.</strong> ${escape(role.gaps.join(", "))}.</p>` : ""}
                ${role.preparation.map(item => `<p>${escape(item)}</p>`).join("")}
                ${disclosure("Explore occupational details", "occupation", occupational(role))}
            </div>
        </section>
        <section class="detail-row next-play">
            <h2>03 / Your next play ${mark("↗")}</h2>
            <div class="detail-body">
                <p class="lead">${escape(role.nextStep)}</p>
                ${data.workspaceEnabled && role.nextStep ? button(
                    data.savedNextPlays.includes(role.code) ? "Saved to action plan" : "Save to action plan",
                    "save-next-play", "control next-play-save", data.savedNextPlays.includes(role.code) ? "✓" : "+",
                    data.savedNextPlays.includes(role.code) ? "disabled" : "") : ""}
                ${role.adjacent ? `<p>Consider an adjacent occupation with shorter typical preparation: <strong>${escape(role.adjacent)}</strong>.</p>` : ""}
            </div>
        </section>
        ${similarCareers(related)}
        <div class="detail-actions">
            <div class="actions">
                ${interestButton(role)}
                ${button("Not for me", "dismiss", "control", "×")}
            </div>
            ${button("Explore another direction", "overview", "text-button", "→")}
        </div>
        <p class="quiet session-note">Interests and dismissals are saved for this session.
            ${escape(explorationNote)}</p>`;
}

function fit(role) {
    const evidence = role.evidence;
    const athletic = role.athleticLinks[0];
    const [work, activity] = role.work[0] ?? [];
    const [topic, words] = role.topics[0] ?? [];
    const lead = evidence ? evidence.text : athletic ? athletic[1] : work ? `${work} → ${activity}` :
        topic ? `${topic} → occupation tasks mention ${words.join(", ")}` :
        role.transfers[0]?.quote ?? "There’s limited profile evidence for this direction.";
    const supporting = [
        evidence?.interest ? `<p>Interest connection · ${escape(evidence.interest)}</p>` : "",
        ...role.work.map(([name, task]) => `<p>${escape(name)} → ${escape(task)}</p>`),
        ...role.topics.map(([name, terms]) => `<p>${escape(name)} → occupation tasks mention ${escape(terms.join(", "))}</p>`),
        ...role.athleticLinks.map(([action, explanation]) =>
            `<p>${escape(explanation)} <span class="quiet">Selected action · ${escape(action)}</span></p>`),
        ...role.transfers.map(({skill, quote, task, source, behavior}) => `<p><strong>${escape(skill)}</strong>
            ${behavior ? ` · ${escape(behavior)} · Selected action` : source ? ` · ${escape(source)}` : ""}
            · “${escape(quote)}”
            ${task ? `<span class="quiet"> · O*NET task: ${escape(task)}</span>` : ""}</p>`),
    ].join("");
    return `
        ${evidence ? `<p class="mono source-label">${escape(evidence.label)}</p>` : ""}
        <p class="lead">${escape(lead)}</p>
        ${evidence?.task ? `<p class="grounded-task"><strong>O*NET task.</strong> ${escape(evidence.task)}</p>` : ""}
        ${role.transfers.length ? `<ul class="chips" aria-label="Confirmed skills used in this role">
            ${role.transfers.map(({skill}) => `<li>${escape(skill)}</li>`).join("")}</ul>` : ""}
        <p class="quiet">These connections suggest work to explore. Occupational proficiency takes further evidence.</p>
        ${supporting ? disclosure("View supporting evidence", "evidence", supporting) : ""}`;
}

function disclosure(label, id, content) {
    return `<details class="disclosure">
        <summary data-focus="${id}"><span>${label}</span><span aria-hidden="true" class="disclosure-icon"></span></summary>
        <div class="disclosure-body">${content}</div>
    </details>`;
}

function occupational(role) {
    return `<p>${escape(role.description)}</p>
        <dl>
            <dt>Typical education</dt><dd>${escape(role.typicalEducation ?? "Unavailable")}</dd>
            <dt>Typical related experience</dt><dd>${escape(role.typicalExperience ?? "Unavailable")}</dd>
        </dl>
        <h3>Typical tasks</h3>
        ${role.tasks.length
            ? `<ul>${role.tasks.map(task => `<li>${escape(task)}</li>`).join("")}</ul>`
            : "<p>Typical tasks are unavailable for this role.</p>"}`;
}

function review(data) {
    const confirmed = Object.entries(data.confirmed);
    return `
        <div class="detail-nav">${button("Back to career discovery", "close-review", "text-button back", "←")}</div>
        <div class="review-heading">
            <p class="mono detail-kicker">Career discovery / Profile evidence</p>
            <h1 class="display" tabindex="-1" data-focus="review-heading">Review your evidence.</h1>
        </div>
        <section class="detail-row">
            <h2><span>01</span> Confirmed skills</h2>
            <div class="detail-body">
                ${confirmed.length ? confirmed.map(([skill, quote]) =>
                    `<p><strong>${escape(skill)}</strong> · “${escape(quote)}”</p>`).join("") :
                    "<p>This profile has no confirmed skills.</p>"}
            </div>
        </section>
        <section class="detail-row">
            <h2><span>02</span> Interests</h2>
            <div class="detail-body">${data.interests.length ?
                `<ul class="chips">${data.interests.map(interest => `<li>${escape(interest)}</li>`).join("")}</ul>` :
                "<p>This profile has no recorded interests.</p>"}</div>
        </section>`;
}

function focusKey(element) {
    return element?.dataset?.focus ||
        (element?.dataset?.action ? `${element.dataset.action}:${element.dataset.value ?? ""}` : "");
}

export default function ({ data, parentElement, setTriggerValue }) {
    const root = parentElement.querySelector(".career-discovery");
    if (!root || !data) return;
    const state = views.get(root) ?? {view: "overview", filter: "all"};
    if (state.profile !== data.profile) {
        Object.assign(state, {profile: data.profile, view: "overview", filter: "all", code: null, relatedCode: null});
    }
    if (data.focusCareer && data.roles.some(role => role.code === data.focusCareer)) {
        Object.assign(state, {view: data.focusRelatedCareer ? "related" : "details", filter: "all",
            code: data.focusCareer, relatedCode: data.focusRelatedCareer ?? null});
    }
    views.set(root, state);
    let activeRole;
    let related;

    function render({ focus = focusKey(parentElement.activeElement), top = false, keepDetails = true } = {}) {
        const openDetails = keepDetails ? [...root.querySelectorAll("details[open] summary")].map(focusKey) : [];
        const listScroll = root.querySelector(".career-list")?.scrollTop ?? 0;
        const roles = allowedRoles(data, state.filter);
        activeRole = roles.find(role => role.code === state.code) ?? roles[0];
        state.code = activeRole?.code;
        related = data.relatedCareers?.[state.code] ?? [];
        const relatedRole = related.find(role => role.code === state.relatedCode);
        if (state.view === "related" && !relatedRole) state.view = "details";
        if (state.view === "details" && !activeRole) state.view = "overview";
        const content = state.view === "review" ? review(data) :
            state.view === "related" ? relatedDetail(activeRole, relatedRole, data.workspaceEnabled) :
            state.view === "details" ? detail(roles, activeRole, related, data) : overview(data, state, roles, activeRole);
        root.innerHTML = shell(data, content);
        const list = root.querySelector(".career-list");
        if (list) list.scrollTop = listScroll;
        for (const summary of root.querySelectorAll("details summary")) {
            if (openDetails.includes(focusKey(summary))) summary.parentElement.open = true;
        }
        const target = [...root.querySelectorAll("[data-focus], [data-action]")].find(el => focusKey(el) === focus);
        const fallback = focus ? root.querySelector("h1") : null;
        (target ?? fallback)?.focus({preventScroll: true});
        if (top) root.querySelector(".masthead").scrollIntoView({block: "start"});
    }

    root.onclick = (event) => {
        const target = event.target.closest("button[data-action]");
        if (!target) return;
        const {action, value} = target.dataset;
        switch (action) {
            case "select":
                state.code = value;
                render();
                break;
            case "filter":
                state.filter = value;
                render();
                break;
            case "details":
                state.view = "details";
                render({focus: "detail-heading", top: true});
                break;
            case "related":
                if (!related.some(role => role.code === value)) break;
                state.relatedCode = value;
                state.view = "related";
                render({focus: "detail-heading", top: true, keepDetails: false});
                break;
            case "back-related":
                state.view = "details";
                render({focus: `related:${state.relatedCode}`, keepDetails: false});
                root.querySelector('.similar-careers')?.scrollIntoView({block: "nearest"});
                break;
            case "overview":
                state.view = "overview";
                render({focus: "overview-heading", top: true});
                break;
            case "home":
                setTriggerValue("action", {kind: "home", view: state.view, code: activeRole?.code,
                    relatedCode: state.relatedCode});
                break;
            case "review":
                if (!data.profiles) {
                    setTriggerValue("action", {kind: "review"});
                    break;
                }
                state.beforeReview = state.view;
                state.view = "review";
                render({focus: "review-heading", top: true});
                break;
            case "close-review":
                state.view = state.beforeReview ?? "overview";
                render({focus: "review:", top: true});
                break;
            case "dismiss":
                state.view = "overview";
                render({focus: "overview-heading", top: true});
                setTriggerValue("action", {kind: action, code: activeRole.code});
                break;
            case "interested":
            case "workspace":
            case "refresh":
            case "save-next-play":
            case "restore":
            case "more":
            case "choose-interests":
                if (state.pending) return;
                state.pending = true;
                setTriggerValue("action", {kind: action, code: activeRole?.code ?? null});
                break;
            case "save-related":
                if (state.pending) return;
                state.pending = true;
                setTriggerValue("action", {kind: action, anchor: activeRole?.code, code: state.relatedCode});
                break;
        }
    };
    root.onchange = (event) => {
        const {picker} = event.target.dataset;
        if (picker === "role") {
            state.code = event.target.value;
            render({keepDetails: false});
        }
        if (picker === "profile") setTriggerValue("action", {kind: "profile", profile: event.target.value});
    };
    state.pending = false;
    render(data.focusCareer ? {focus: "detail-heading", top: true} : {});
}
