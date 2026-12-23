// Usput — minimalan vanilla JS. Samo UX poboljšanja; server je izvor istine.
(function () {
  "use strict";

  // Zamjena polazišta i odredišta u hero pretrazi.
  var swap = document.getElementById("swap-btn");
  if (swap) {
    swap.addEventListener("click", function () {
      var origin = document.getElementById("s-origin");
      var dest = document.getElementById("s-destination");
      if (origin && dest) {
        var tmp = origin.value;
        origin.value = dest.value;
        dest.value = tmp;
      }
    });
  }

  // Popunjavanje demo računa na stranici prijave.
  var fillButtons = document.querySelectorAll(".demo-fill");
  fillButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var email = btn.getAttribute("data-email");
      var pass = btn.getAttribute("data-password");
      var emailInput = document.getElementById("l-email");
      var passInput = document.getElementById("l-password");
      if (emailInput) emailInput.value = email;
      if (passInput) passInput.value = pass;
      if (emailInput) emailInput.focus();
    });
  });
})();
