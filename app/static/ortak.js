// P3-09 — Tüm ekranlarda ortak: öğrenci veya dönem seçilince sayfayı yeni seçimle aç
for (const form of document.querySelectorAll(".oto-gonder")) {
  form.addEventListener("change", () => {
    const leaving = new CustomEvent("sayfa-degisiyor", { cancelable: true });
    if (window.dispatchEvent(leaving)) {
      form.submit();
    } else {
      form.reset(); // kullanıcı vazgeçti; liste eski seçime dönsün
    }
  });
}
