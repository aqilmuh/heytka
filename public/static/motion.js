// Loading spinner on form buttons; the button keeps its size
document.addEventListener("submit", (e) => e.submitter?.classList.add("loading"));
window.addEventListener("pageshow", () => document.querySelectorAll(".loading").forEach((b) => b.classList.remove("loading")));

document.querySelectorAll(".reveal").forEach((button) => (button.onclick = () => {
    const input = button.previousElementSibling;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", show);
}));

// Show dates in the viewer's own time zone
document.querySelectorAll("time[datetime]").forEach((t) => {
    const date = new Date(t.dateTime);
    const time = "time" in t.dataset ? " " + date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) : "";
    t.textContent = date.toLocaleDateString("en-CA") + time;
});

// Tick the password rule as it is met
const rule = document.querySelector("#rule");
if (rule) document.querySelector("#password").addEventListener("input", (e) => {
    rule.textContent = (e.target.value.length >= 8 ? "✓" : "○") + " At least 8 characters";
});
