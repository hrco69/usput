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

  // Profil dropdown u headeru.
  var trigger = document.getElementById("profile-trigger");
  var menu = document.getElementById("profile-menu");
  if (trigger && menu) {
    var closeMenu = function () {
      menu.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
    };
    var openMenu = function () {
      menu.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
    };
    trigger.addEventListener("click", function (e) {
      e.stopPropagation();
      if (menu.hidden) { openMenu(); } else { closeMenu(); }
    });
    document.addEventListener("click", function (e) {
      if (!menu.hidden && !menu.contains(e.target) && !trigger.contains(e.target)) {
        closeMenu();
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !menu.hidden) {
        closeMenu();
        trigger.focus();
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
