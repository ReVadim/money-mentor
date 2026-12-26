"use strict";

document.documentElement.dataset.js = "1";

const root = document.documentElement;
const metaTheme = document.querySelector('meta[name="theme-color"]');
const THEME_COLORS = { dark: "#10151c", light: "#f5f7fa" };

function applyAutoTheme() {
    if (root.dataset.themeMode !== "auto") return;
    const [fromH, fromM] = (root.dataset.dayFrom || "07:00").split(":").map(Number);
    const [toH, toM] = (root.dataset.dayTo || "21:30").split(":").map(Number);
    const now = new Date();
    const minutes = now.getHours() * 60 + now.getMinutes();
    const start = fromH * 60 + fromM;
    const end = toH * 60 + toM;
    let light;
    if (start === end) {
        light = false;
    } else if (start < end) {
        light = minutes >= start && minutes < end;
    } else {
        light = minutes >= start || minutes < end;
    }
    const theme = light ? "light" : "dark";
    root.dataset.theme = theme;
    if (metaTheme) metaTheme.content = THEME_COLORS[theme];
}

applyAutoTheme();
setInterval(applyAutoTheme, 30000);

const balanceValue = document.querySelector(".balance-value");
if (balanceValue) {
    const fitBalanceValue = () => {
        balanceValue.style.fontSize = "";
        const base = parseFloat(getComputedStyle(balanceValue).fontSize);
        let size = base;
        while (balanceValue.scrollWidth > balanceValue.clientWidth && size > 12) {
            size -= 1;
            balanceValue.style.fontSize = `${size}px`;
        }
    };
    fitBalanceValue();
    window.addEventListener("resize", fitBalanceValue);
}

const themeSelect = document.getElementById("theme");
const themeTimes = document.querySelector("[data-theme-times]");
if (themeSelect && themeTimes) {
    const syncTimes = () => {
        themeTimes.hidden = themeSelect.value !== "auto";
    };
    themeSelect.addEventListener("change", syncTimes);
    syncTimes();
}

document.querySelectorAll("[data-schedule-form]").forEach((form) => {
    const dayInput = form.querySelector("#ai-day");
    const weekdayInputs = form.querySelectorAll("input[name=\"weekdays\"]");
    const modeInputs = form.querySelectorAll("input[name=\"schedule_mode\"]");
    if (!dayInput || !weekdayInputs.length || !modeInputs.length) return;
    const sync = () => {
        const mode = form.querySelector("input[name=\"schedule_mode\"]:checked").value;
        dayInput.disabled = mode !== "month";
        weekdayInputs.forEach((box) => {
            box.disabled = mode !== "week";
        });
    };
    modeInputs.forEach((radio) => radio.addEventListener("change", sync));
    sync();
});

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

const userMenu = document.querySelector("[data-user-menu]");
if (userMenu) {
    const menuToggle = userMenu.querySelector("[data-user-menu-toggle]");
    const menuPanel = userMenu.querySelector("[data-user-menu-panel]");
    const setMenuOpen = (open) => {
        menuPanel.hidden = !open;
        menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
    };
    menuToggle.addEventListener("click", () => {
        setMenuOpen(menuPanel.hidden);
    });
    document.addEventListener("click", (event) => {
        if (!menuPanel.hidden && !userMenu.contains(event.target)) setMenuOpen(false);
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") setMenuOpen(false);
    });
}

const calendar = document.querySelector("[data-calendar]");
if (calendar) {
    const calToggle = calendar.querySelector("[data-calendar-toggle]");
    const calPop = calendar.querySelector("[data-calendar-pop]");
    const calTitle = calendar.querySelector("[data-calendar-title]");
    const calGrid = calendar.querySelector("[data-calendar-grid]");
    const calPrev = calendar.querySelector("[data-calendar-prev]");
    const calNext = calendar.querySelector("[data-calendar-next]");
    const calClose = calendar.querySelector("[data-calendar-close]");
    const monthNames = (calendar.dataset.months || "").split("|");
    const weekdayNames = (calendar.dataset.weekdays || "").split("|");
    const todayParts = (calendar.dataset.today || "").split("-").map(Number);
    let calYear = todayParts[0];
    let calMonth = todayParts[1];
    const calCell = (className, text) => {
        const cell = document.createElement("span");
        cell.className = className;
        if (text !== undefined) cell.textContent = text;
        return cell;
    };
    const renderCalendar = () => {
        calTitle.textContent = `${monthNames[calMonth - 1]} ${calYear}`;
        calGrid.textContent = "";
        weekdayNames.forEach((wd) => calGrid.appendChild(calCell("cal-wd", wd)));
        const offset = (new Date(calYear, calMonth - 1, 1).getDay() + 6) % 7;
        const daysInMonth = new Date(calYear, calMonth, 0).getDate();
        for (let i = 0; i < offset; i += 1) calGrid.appendChild(calCell("cal-day cal-empty"));
        for (let day = 1; day <= daysInMonth; day += 1) {
            let cls = "cal-day";
            if (calYear === todayParts[0] && calMonth === todayParts[1] && day === todayParts[2]) {
                cls += " cal-today";
            }
            calGrid.appendChild(calCell(cls, String(day)));
        }
        for (let i = offset + daysInMonth; i % 7 !== 0; i += 1) {
            calGrid.appendChild(calCell("cal-day cal-empty"));
        }
    };
    const setCalendarOpen = (open) => {
        calPop.hidden = !open;
        calToggle.setAttribute("aria-expanded", open ? "true" : "false");
        if (open) {
            calYear = todayParts[0];
            calMonth = todayParts[1];
            renderCalendar();
        }
    };
    calToggle.addEventListener("click", () => setCalendarOpen(calPop.hidden));
    calPrev.addEventListener("click", () => {
        calMonth -= 1;
        if (calMonth < 1) {
            calMonth = 12;
            calYear -= 1;
        }
        renderCalendar();
    });
    calNext.addEventListener("click", () => {
        calMonth += 1;
        if (calMonth > 12) {
            calMonth = 1;
            calYear += 1;
        }
        renderCalendar();
    });
    calClose.addEventListener("click", () => setCalendarOpen(false));
    document.addEventListener("click", (event) => {
        if (!calPop.hidden && !calendar.contains(event.target)) setCalendarOpen(false);
    });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") setCalendarOpen(false);
    });
}

const deleteInput = document.querySelector("[data-delete-confirm]");
const deleteButton = document.querySelector("[data-delete-btn]");
if (deleteInput && deleteButton) {
    deleteInput.addEventListener("input", () => {
        deleteButton.disabled = true;
    });
    deleteInput.addEventListener("change", () => {
        deleteButton.disabled = false;
    });
}
