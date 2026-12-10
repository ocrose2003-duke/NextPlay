function drawTrajectory(canvas) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(canvas.width / 1000, 0, 0, canvas.height / 850, 0, 0);
    ctx.clearRect(0, 0, 1000, 850);

    function line(x1, y1, x2, y2) {
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
    }

    ctx.strokeStyle = "rgba(218, 229, 255, .14)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 28; x < 1000; x += 71) line(x, 0, x, 850);
    for (let y = 71; y < 850; y += 71) line(28, y, 972, y);
    ctx.stroke();

    ctx.strokeStyle = "rgba(224, 232, 255, .40)";
    ctx.lineWidth = 1.35;
    ctx.beginPath();
    line(90, 426, 910, 426);
    line(500, 32, 500, 818);
    ctx.stroke();

    for (const [xRadius, yRadius, rotation] of [[326, 326, 0], [201, 326, .66], [201, 326, -.66]]) {
        ctx.beginPath();
        ctx.ellipse(500, 426, xRadius, yRadius, rotation, 0, Math.PI * 2);
        ctx.stroke();
    }

    ctx.strokeStyle = "rgba(255, 255, 255, .70)";
    ctx.lineWidth = 2.8;
    ctx.setLineDash([1.5, 23.5]);
    ctx.beginPath();
    ctx.arc(500, 426, 249, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.strokeStyle = "#f2f1e8";
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    for (const [x, y] of [[321, 224], [646, 289], [659, 568]]) {
        line(x - 12, y - 12, x + 12, y + 12);
        line(x + 12, y - 12, x - 12, y + 12);
    }
    ctx.stroke();

    const lime = "#d7fc59";
    ctx.strokeStyle = lime;
    ctx.lineWidth = 5.5;
    ctx.beginPath();
    ctx.moveTo(137, 646);
    ctx.bezierCurveTo(354, 686, 268, 360, 399, 365);
    ctx.bezierCurveTo(460, 365, 527, 424, 595, 388);
    ctx.bezierCurveTo(677, 344, 661, 188, 836, 180);
    ctx.stroke();

    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(810, 165);
    ctx.lineTo(836, 180);
    ctx.lineTo(810, 197);
    ctx.stroke();
    ctx.lineCap = "butt";

    ctx.fillStyle = "#2645f4";
    ctx.beginPath();
    ctx.arc(271, 559, 17, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = lime;
    ctx.beginPath();
    ctx.arc(500, 426, 74, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = "#151e23";
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(472, 451);
    ctx.lineTo(527, 396);
    ctx.moveTo(477, 396);
    ctx.lineTo(527, 396);
    ctx.lineTo(527, 446);
    ctx.stroke();
}

export default function ({ parentElement, data, setTriggerValue }) {
    const landing = parentElement.querySelector(".landing");
    const dialog = landing.querySelector("dialog");
    const top = landing.querySelector("#top");
    landing.querySelector("[data-demo]").hidden = !data?.demo;
    landing.querySelector("[data-profile]").hidden = !data?.workspace;
    landing.querySelectorAll(".launch-label").forEach(label => {
        label.dataset.original ||= label.textContent;
        label.textContent = data?.returning ? "Resume discovery" : label.dataset.original;
    });
    drawTrajectory(landing.querySelector("canvas"));

    function handleClick(event) {
        if (event.target.closest("[data-profile]") && data?.workspace) {
            setTriggerValue("action", "profile");
            return;
        }
        if (event.target.closest("[data-demo]") && data?.demo) {
            top.scrollIntoView({ behavior: "instant" });
            setTriggerValue("action", "demo");
            return;
        }
        if (event.target.closest("[data-launch]")) {
            if (data?.integrated) {
                top.scrollIntoView({ behavior: "instant" });
                setTriggerValue("action", "start");
            } else {
                dialog.showModal();
            }
            return;
        }

        const link = event.target.closest("[data-jump]");
        if (!link) return;

        event.preventDefault();
        const target = parentElement.querySelector(link.hash);
        target.focus({ preventScroll: true });
        target.scrollIntoView({
            behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
            block: "start",
        });
    }

    landing.addEventListener("click", handleClick);
    return () => landing.removeEventListener("click", handleClick);
}
