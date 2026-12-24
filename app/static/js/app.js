"use strict";

document.documentElement.dataset.js = "1";

if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
        navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
}

let installEvent = null;

window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    installEvent = event;
    const button = document.getElementById("install-btn");
    if (button) button.hidden = false;
});

const installButton = document.getElementById("install-btn");
if (installButton) {
    installButton.addEventListener("click", () => {
        if (!installEvent) return;
        installEvent.prompt();
        installEvent = null;
        installButton.hidden = true;
    });
}
