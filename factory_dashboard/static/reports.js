// Reports page week select (F59-07: one select box replaces the strip).

document.addEventListener("DOMContentLoaded", function () {
  var selects = document.querySelectorAll("[data-reports-week-select]");
  selects.forEach(function (select) {
    select.addEventListener("change", function () {
      if (select.value) {
        location.href = select.value;
      }
    });
  });
});
