/*
 * Mobile menu (☰) collapse and top-menu dropdowns, without jQuery.
 * Replaces jQuery 1.12.4 + bootstrap.js 3.3.7 and mirrors the two Bootstrap
 * data-api plugins the templates use, so the same classes and aria
 * attributes change at the same moments:
 *   [data-toggle="collapse"]: target gets collapse/collapsing/in, 0.35s height animation
 *   [data-toggle="dropdown"]: parent gets "open"; outside click, Escape, arrow keys
 * The CSS for those classes is still Bootstrap 3's (css/bootstrap.min.css).
 */
(function () {
  'use strict';

  var TRANSITION_MS = 350; // .collapsing { transition: height .35s ease }

  // jQuery's .height(value) on a border-box element adds vertical padding+border.
  function setHeight(el, contentHeight) {
    var cs = getComputedStyle(el);
    var extra = cs.boxSizing === 'border-box'
      ? ['borderTopWidth', 'borderBottomWidth', 'paddingTop', 'paddingBottom']
          .reduce(function (sum, p) { return sum + parseFloat(cs[p]); }, 0)
      : 0;
    el.style.height = (contentHeight + extra) + 'px';
  }

  function contentHeight(el) {
    var cs = getComputedStyle(el);
    return el.offsetHeight - ['borderTopWidth', 'borderBottomWidth', 'paddingTop', 'paddingBottom']
      .reduce(function (sum, p) { return sum + parseFloat(cs[p]); }, 0);
  }

  // Collapse ---------------------------------------------------------------

  function toggleCollapse(trigger) {
    var target = document.querySelector(trigger.getAttribute('data-target'));
    if (!target || target.dataset.transitioning) return;
    var show = !target.classList.contains('in');

    if (show) {
      target.classList.remove('collapse');
      target.classList.add('collapsing');
      setHeight(target, 0);
    } else {
      setHeight(target, contentHeight(target));
      void target.offsetHeight; // reflow, so the height animates from here
      target.classList.add('collapsing');
      target.classList.remove('collapse', 'in');
    }
    target.setAttribute('aria-expanded', String(show));
    trigger.classList.toggle('collapsed', !show);
    trigger.setAttribute('aria-expanded', String(show));
    target.dataset.transitioning = '1';

    setTimeout(function () {
      target.classList.remove('collapsing');
      target.classList.add('collapse');
      if (show) {
        target.classList.add('in');
        target.style.height = '';
      }
      delete target.dataset.transitioning;
    }, TRANSITION_MS);
    setHeight(target, show ? target.scrollHeight : 0);
  }

  // Dropdown ---------------------------------------------------------------

  var DROPDOWN = '[data-toggle="dropdown"]';

  function clearMenus() {
    document.querySelectorAll('.dropdown-backdrop').forEach(function (b) { b.remove(); });
    document.querySelectorAll(DROPDOWN).forEach(function (toggle) {
      var parent = toggle.parentElement;
      if (!parent.classList.contains('open')) return;
      toggle.setAttribute('aria-expanded', 'false');
      parent.classList.remove('open');
    });
  }

  function toggleDropdown(toggle) {
    var parent = toggle.parentElement;
    var isActive = parent.classList.contains('open');
    clearMenus();
    if (isActive) return;
    if ('ontouchstart' in document.documentElement && !parent.closest('.navbar-nav')) {
      // Touch browsers don't send taps on plain content to document: catch them.
      var backdrop = document.createElement('div');
      backdrop.className = 'dropdown-backdrop';
      backdrop.addEventListener('click', clearMenus);
      toggle.after(backdrop);
    }
    toggle.focus();
    toggle.setAttribute('aria-expanded', 'true');
    parent.classList.add('open');
  }

  function dropdownKeydown(e, from) {
    var key = e.key;
    if (['ArrowUp', 'ArrowDown', 'Escape', ' ', 'Spacebar'].indexOf(key) === -1) return;
    if (/input|textarea/i.test(e.target.tagName)) return;
    e.preventDefault();
    e.stopPropagation();

    var parent = from.parentElement; // toggle and menu are siblings in one <li>
    var toggle = parent.querySelector(DROPDOWN);
    var isActive = parent.classList.contains('open');
    if (!toggle) return;
    if ((!isActive && key !== 'Escape') || (isActive && key === 'Escape')) {
      if (key === 'Escape') toggle.focus();
      toggleDropdown(toggle);
      return;
    }
    var items = Array.prototype.filter.call(
      parent.querySelectorAll('.dropdown-menu li:not(.disabled) a'),
      function (a) { return a.offsetWidth || a.offsetHeight || a.getClientRects().length; });
    if (!items.length) return;
    var index = items.indexOf(e.target);
    if (key === 'ArrowUp' && index > 0) index--;
    if (key === 'ArrowDown' && index < items.length - 1) index++;
    if (index === -1) index = 0;
    items[index].focus();
  }

  // Wiring (delegated, like Bootstrap's data-api) --------------------------

  document.addEventListener('click', function (e) {
    var collapse = e.target.closest('[data-toggle="collapse"]');
    if (collapse) toggleCollapse(collapse);

    var dropdown = e.target.closest(DROPDOWN);
    if (dropdown) {
      e.preventDefault();
      toggleDropdown(dropdown);
    } else if (e.button !== 2) {
      clearMenus();
    }
  });

  document.addEventListener('keydown', function (e) {
    var from = e.target.closest && (e.target.closest(DROPDOWN) || e.target.closest('.dropdown-menu'));
    if (from) dropdownKeydown(e, from);
  });
})();
