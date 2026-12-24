"use strict";

(function () {
    const root = document.getElementById("calc");
    if (!root) return;

    const display = root.querySelector("[data-display]");
    const hidden = root.querySelector("[data-amount]");
    const hiddenSource = root.querySelector("[data-source-input]");
    const submit = root.querySelector("[data-submit]");
    const sourceButtons = Array.from(root.querySelectorAll("[data-source]"));
    const maxLen = 9;
    let value = "";
    let source = "";

    function render() {
        display.textContent = value === "" ? "0" : Number(value).toLocaleString("ru-RU");
        hidden.value = value;
        if (hiddenSource) hiddenSource.value = source;
        const hasValue = value !== "" && Number(value) > 0;
        submit.disabled = root.dataset.mode === "income" ? !(hasValue && source) : !hasValue;
        sourceButtons.forEach((btn) => {
            btn.classList.toggle("selected", btn.dataset.source === source);
        });
    }

    root.addEventListener("click", (event) => {
        const btn = event.target.closest("button");
        if (!btn) return;
        if (btn.dataset.digit !== undefined) {
            const digit = btn.dataset.digit;
            if (value.length < maxLen) {
                value = value === "0" ? digit : value + digit;
            }
        } else if (btn.dataset.action === "backspace") {
            value = value.slice(0, -1);
        } else if (btn.dataset.action === "clear") {
            value = "";
        } else if (btn.dataset.source) {
            source = source === btn.dataset.source ? "" : btn.dataset.source;
        }
        render();
    });

    render();
})();
