// P3-09 — Tüm ekranlarda ortak: öğrenci seçilince sayfayı o öğrenciyle aç
const picker = document.getElementById("ogrenci-sec");
picker?.addEventListener("change", () => picker.form.submit());
