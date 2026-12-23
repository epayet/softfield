// Reports page week select (F59-07: one select box replaces the strip) and who-did-what
// sorting (F59-13: tap a heading to sort by any column, again to flip).

document.addEventListener("DOMContentLoaded", function () {
  var selects = document.querySelectorAll("[data-reports-week-select]");
  selects.forEach(function (select) {
    select.addEventListener("change", function () {
      if (select.value) {
        location.href = select.value;
      }
    });
  });

  var projectSelect = document.querySelector("[data-reports-project-select]");
  if (projectSelect) {
    projectSelect.addEventListener("change", function () {
      var currentWeek = document.querySelector("[data-reports-week-select]");
      if (currentWeek) {
        var weekHref = currentWeek.value;
        if (weekHref) {
          var url = new URL(weekHref, location.origin);
          if (projectSelect.value) {
            url.searchParams.set("scope", projectSelect.value);
          } else {
            url.searchParams.delete("scope");
          }
          location.href = url.toString();
        }
      }
    });
  }

  var whoTable = document.getElementById("who");
  if (!whoTable) return;

  var note = whoTable.closest(".report-who").querySelector(".sorted-by");
  var ths = whoTable.querySelectorAll("thead th");
  var names = ["agent", "job", "jobs", "passed", "hours", "dollars"];
  var key = 5, down = true;

  function draw() {
    var rows = Array.from(whoTable.querySelectorAll("tbody tr"));
    rows.sort(function (a, b) {
      var aCell = a.children[key], bCell = b.children[key];
      var x =
        aCell.dataset.v != null
          ? parseFloat(aCell.dataset.v)
          : aCell.textContent.trim();
      var y =
        bCell.dataset.v != null
          ? parseFloat(bCell.dataset.v)
          : bCell.textContent.trim();
      var c;
      if (aCell.dataset.v != null) {
        c = x - y;
      } else {
        c = String(x).localeCompare(String(y));
      }
      return down ? -c : c;
    });
    var tbody = whoTable.querySelector("tbody");
    rows.forEach(function (row) {
      tbody.appendChild(row);
    });
    ths.forEach(function (th, i) {
      if (i === key)
        th.setAttribute("aria-sort", down ? "descending" : "ascending");
      else th.removeAttribute("aria-sort");
    });
    if (note) {
      var dir =
        down
          ? (key < 2 ? "Z to A" : "most first")
          : (key < 2 ? "A to Z" : "least first");
      note.textContent =
        "Sorted by " +
        names[key] +
        ", " +
        dir +
        " · tap a heading to sort by it, again to flip";
    }
  }

  whoTable.querySelectorAll("thead th button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var k = Number(btn.dataset.k);
      if (k === key) down = !down;
      else {
        key = k;
        down = k >= 2;
      }
      draw();
    });
  });
});
