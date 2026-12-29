// P3-09 — Profil düzenleme penceresi (FR-01). Kayıt PUT /api/students/{id} ile yapılır.
const dialog = document.getElementById("profil");
const form = document.getElementById("profil-form");
const errorBox = document.getElementById("profil-hata");
const saveButton = form.querySelector("button[type=submit]");

document.getElementById("profil-ac").addEventListener("click", () => {
  form.reset();
  errorBox.hidden = true;
  dialog.showModal();
});
document.getElementById("profil-kapat").addEventListener("click", () => dialog.close());

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  saveButton.disabled = true;
  try {
    const response = await fetch(form.dataset.url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        takma_ad: form.elements.takma_ad.value,
        seviye: Number(form.elements.seviye.value),
        hedef: form.elements.hedef.value.trim() || null,
      }),
    });
    if (response.ok) {
      window.location.reload();
      return;
    }
    if (response.status === 409) {
      showError("Bu takma ad kullanılıyor. Başka bir takma ad yazın.");
    } else if (response.status === 422) {
      showError("Bilgiler kaydedilemedi. Takma ad ve hedef en az 2 karakter olmalı, takma ad @ içermemeli.");
    } else {
      showError("Profil kaydedilemedi. Sayfayı yenileyip tekrar deneyin.");
    }
  } catch {
    showError("Sunucuya ulaşılamadı. Bağlantıyı kontrol edip tekrar deneyin.");
  }
  saveButton.disabled = false;
});
