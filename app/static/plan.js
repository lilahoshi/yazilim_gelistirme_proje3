// P3-09 — Dönem planı: ders seçimi, canlı kural kontrolü ve kaydetme (FR-04, FR-05, AC-01)
// AKTS ve kurallar burada hesaplanmaz; özet her seçimde sunucudan (/plan/ozet) gelir.

const root = document.getElementById("plan");
const boxes = [...root.querySelectorAll("input[name=ders]")];
const summary = document.getElementById("ozet-alani");
const message = document.getElementById("plan-mesaj");
const badge = document.getElementById("plan-etiket");
const saveButton = document.getElementById("plan-kaydet");
const draftButton = document.getElementById("plan-taslak");
const search = document.getElementById("ders-ara");
const onlyEligible = document.getElementById("yalniz-uygun");

let planId = root.dataset.plan;
let planStatus = root.dataset.durum;
let summaryReady = true; // ekrandaki özet, şu anki seçime mi ait?
let saving = false;
let summaryRequest = null;

// Kutunun defaultChecked değeri = veri tabanındaki son hali.
const isDirty = () => boxes.some((box) => box.checked !== box.defaultChecked);
const selectedCodes = () => boxes.filter((box) => box.checked).map((box) => box.value);

function show(text, kind = "") {
  message.textContent = text;
  message.dataset.tur = kind;
}

function describe() {
  const { toplam, sinir, sorun, gecerli } = summary.firstElementChild.dataset;
  const total = `${toplam} / ${sinir} AKTS`;
  if (gecerli !== "evet") return `${total}, ${sorun} sorun var. Şimdilik taslak olarak saklanabilir.`;
  return isDirty() ? `${total}, değişiklikler kaydedilmedi.` : total;
}

function refreshControls() {
  const valid = summaryReady && summary.firstElementChild.dataset.gecerli === "evet";
  const dirty = isDirty();
  const hasCourses = selectedCodes().length > 0;
  saveButton.disabled = saving || !valid || !hasCourses || (!dirty && planStatus === "kaydedildi");
  draftButton.disabled = saving || !dirty;
  badge.hidden = !planStatus;
  badge.textContent = planStatus === "kaydedildi" ? "Kaydedildi" : "Taslak";
  badge.classList.toggle("etiket-tamam", planStatus === "kaydedildi");
}

async function refreshSummary() {
  summaryRequest?.abort(); // hızlı seçimlerde eski yanıt yenisinin üzerine yazmasın
  const request = new AbortController();
  summaryRequest = request;
  summaryReady = false;
  summary.classList.add("ozet-bekliyor");
  refreshControls();

  const query = new URLSearchParams({ ogrenci_id: root.dataset.ogrenci, donem_id: root.dataset.donem });
  for (const code of selectedCodes()) query.append("ders", code);
  try {
    const response = await fetch(`/plan/ozet?${query}`, { signal: request.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const html = await response.text();
    if (request !== summaryRequest) return;
    summary.innerHTML = html;
    summaryReady = true;
    summary.classList.remove("ozet-bekliyor");
    show(describe());
  } catch {
    if (request !== summaryRequest) return;
    show("Kurallar kontrol edilemedi. Bağlantıyı kontrol edip seçimi tekrar değiştirin.", "hata");
  }
  refreshControls();
}

async function save(status) {
  const codes = selectedCodes();
  saving = true;
  refreshControls();
  show("Kaydediliyor…");
  try {
    const body = planId
      ? { durum: status, ders_kodlari: codes }
      : { ogrenci_id: Number(root.dataset.ogrenci), donem_id: Number(root.dataset.donem), durum: status, ders_kodlari: codes };
    const response = await fetch(planId ? `/api/plans/${planId}` : "/api/plans", {
      method: planId ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (response.ok) {
      const plan = await response.json();
      planId = String(plan.id);
      planStatus = plan.durum;
      for (const box of boxes) box.defaultChecked = plan.ders_kodlari.includes(box.value);
      show(status === "kaydedildi" ? "Plan kaydedildi." : "Taslak saklandı.", "tamam");
    } else if (response.status === 404 || response.status === 409) {
      show("Bu plan başka bir yerde değiştirilmiş. Sayfayı yenileyip tekrar deneyin.", "hata");
    } else if (response.status === 422) {
      show("Plan kurallara uymadığı için kaydedilemedi. Sayfayı yenileyip sorunları kontrol edin.", "hata");
    } else {
      show("Plan kaydedilemedi. Biraz sonra tekrar deneyin.", "hata");
    }
  } catch {
    show("Sunucuya ulaşılamadı, plan kaydedilmedi. Tekrar deneyin.", "hata");
  }
  saving = false;
  refreshControls();
}

// Arama: büyük/küçük harf ve Türkçe karakter farkını yok sayar ("yazilim" → "Yazılım")
const fold = (text) =>
  text.toLocaleLowerCase("tr").replaceAll("ı", "i").normalize("NFD").replace(/[\u0300-\u036f]/g, "");

function filterCourses() {
  const wanted = fold(search.value.trim());
  let visible = 0;
  for (const box of boxes) {
    const row = box.closest("li");
    const name = `${box.value} ${row.querySelector(".ad").firstChild.textContent}`;
    const eligible = !onlyEligible.checked || row.dataset.uygun === "evet" || box.checked;
    row.hidden = !(eligible && fold(name).includes(wanted));
    if (!row.hidden) visible += 1;
  }
  document.getElementById("ders-yok").hidden = visible > 0;
}

for (const box of boxes) {
  // Kaynak veri tabanıdır: tarayıcının hatırladığı eski işaretleri yok say.
  box.checked = box.defaultChecked;
  box.addEventListener("change", refreshSummary);
}
search.addEventListener("input", filterCourses);
onlyEligible.addEventListener("change", filterCourses);
saveButton.addEventListener("click", () => save("kaydedildi"));
draftButton.addEventListener("click", () => save("taslak"));

let leaveConfirmed = false;
window.addEventListener("sayfa-degisiyor", (event) => {
  if (!isDirty()) return;
  leaveConfirmed = window.confirm("Kaydedilmemiş değişiklikler silinecek. Devam edilsin mi?");
  if (!leaveConfirmed) event.preventDefault();
});
window.addEventListener("beforeunload", (event) => {
  if (isDirty() && !leaveConfirmed) event.preventDefault();
});

show(describe());
refreshControls();
