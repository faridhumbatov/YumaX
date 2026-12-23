// YumaX - minimal vanilla JS (xidmət qiyməti hesablama, boks və vaxt slotu seçimi)

document.addEventListener("DOMContentLoaded", () => {
  // 1. Xidmət seçildikdə qiymət və müddəti avtomatik göstər
  const serviceSelect = document.getElementById("service_option_id");
  const priceEl = document.getElementById("estimate-price");
  const durationEl = document.getElementById("estimate-duration");

  function updateEstimate() {
    if (!serviceSelect || !priceEl || !durationEl) return;
    const opt = serviceSelect.options[serviceSelect.selectedIndex];
    if (!opt) return;
    const price = opt.getAttribute("data-price") || "-";
    const duration = opt.getAttribute("data-duration") || "-";
    priceEl.textContent = `${price} AZN`;
    durationEl.textContent = `${duration} dəqiqə`;
  }

  if (serviceSelect) {
    serviceSelect.addEventListener("change", updateEstimate);
    updateEstimate();
  }

  // 2. Canlı boks sxemində boksa kliklədikdə formda həmin boksu seç
  const baySelect = document.getElementById("bay_id");
  const bayTiles = document.querySelectorAll(".bay-tile[data-bay-id]");

  function highlightSelectedBay() {
    if (!baySelect) return;
    const selectedId = baySelect.value;
    bayTiles.forEach((tile) => {
      if (tile.getAttribute("data-bay-id") === selectedId) {
        tile.classList.add("selected");
      } else {
        tile.classList.remove("selected");
      }
    });
  }

  bayTiles.forEach((tile) => {
    tile.addEventListener("click", () => {
      if (!baySelect) return;
      baySelect.value = tile.getAttribute("data-bay-id");
      highlightSelectedBay();
    });
  });

  if (baySelect) {
    baySelect.addEventListener("change", highlightSelectedBay);
    highlightSelectedBay();
  }

  // 3. Sürətli vaxt slotu düymələri
  const slotInput = document.getElementById("slot_time");
  const slotChips = document.querySelectorAll(".slot-chip[data-slot]");

  slotChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      if (!slotInput) return;
      slotInput.value = chip.getAttribute("data-slot");
      slotChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
    });
  });

  // 4. Filtr tətbiq olunduqda birbaşa avtoyuma siyahısına sürüşdür
  const directoryEl = document.querySelector("[data-scroll-to-list='true']");
  if (directoryEl) {
    directoryEl.scrollIntoView({ behavior: "instant", block: "start" });
  }
});
