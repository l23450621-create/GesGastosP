document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-password-toggle]");
  if (!button) return;

  const control = button.closest(".password-control");
  const input = control?.querySelector("input");
  if (!input) return;

  const showing = input.type === "password";
  input.type = showing ? "text" : "password";
  button.setAttribute("aria-pressed", String(showing));
  button.setAttribute("aria-label", showing ? "Ocultar contraseña" : "Mostrar contraseña");
  button.setAttribute("title", showing ? "Ocultar contraseña" : "Mostrar contraseña");
});

document.querySelectorAll("[data-profile-form]").forEach((form) => {
  const saveButton = form.querySelector("[data-profile-save]");
  if (!saveButton) return;

  const editableFields = Array.from(form.elements).filter((field) =>
    field.name &&
    !["hidden", "submit", "button", "reset"].includes(field.type) &&
    !field.readOnly &&
    !field.disabled
  );
  const hasErrors = form.dataset.profileInvalid === "true";

  const updateSaveState = () => {
    const changed = editableFields.some((field) => field.value !== field.defaultValue);
    saveButton.disabled = !(changed || hasErrors);
  };

  form.addEventListener("input", updateSaveState);
  form.addEventListener("change", updateSaveState);
  updateSaveState();
});

document.querySelectorAll("[data-actions-dropdown]").forEach((dropdown) => {
  dropdown.addEventListener("toggle", () => {
    if (!dropdown.open) return;
    document.querySelectorAll("[data-actions-dropdown]").forEach((other) => {
      if (other !== dropdown) other.open = false;
    });
  });
});

document.addEventListener("click", (event) => {
  document.querySelectorAll("[data-actions-dropdown][open]").forEach((dropdown) => {
    if (!dropdown.contains(event.target)) dropdown.open = false;
  });
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  document.querySelectorAll("[data-actions-dropdown][open]").forEach((dropdown) => {
    dropdown.open = false;
    dropdown.querySelector("summary")?.focus();
  });
});

document.querySelectorAll("[data-movement-type]").forEach((typeSelect) => {
  const form = typeSelect.form;
  const categorySelect = form?.querySelector("[data-movement-category]");
  if (!categorySelect) return;

  const updateCategoryOptions = (clearIncompatible = false) => {
    const type = typeSelect.value;
    const selected = categorySelect.selectedOptions[0];
    if (clearIncompatible && selected?.dataset.categoryType && type && selected.dataset.categoryType !== type) {
      categorySelect.value = "";
    }
    categorySelect.querySelectorAll("optgroup[data-category-group]").forEach((group) => {
      group.hidden = Boolean(type && group.dataset.categoryGroup !== type);
    });
    categorySelect.querySelectorAll("option[data-category-type]").forEach((option) => {
      option.hidden = Boolean(type && option.dataset.categoryType !== type);
    });
  };

  typeSelect.addEventListener("change", () => updateCategoryOptions(true));
  updateCategoryOptions();
});
