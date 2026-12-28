// F67 D4: a choice. An option off the lead's pick is the point's comment, "Chose: <label>" and
// on the next line what the owner adds; the pick again empties it. The input event tells the
// count, the deck's dot and the tab's kept comments (deck.js), as typing does.
(function () {
  var active = null;

  function findChoice(point) {
    var words = point.querySelector('.choice-words');
    words.addEventListener('input', function () {
      var point = words.closest('.key-point');
      var options = Array.from(point.querySelectorAll('.choice-option'));
      var pick = options[+point.querySelector('.choice-options').dataset.pick];
      var comment = point.querySelector('textarea.comment');
      var chosen = options.find(function (o) { return o.getAttribute('aria-pressed') === 'true'; });
      if (!chosen) return;
      var added = words.value.trim();
      comment.value = chosen === pick ? '' : 'Chose: ' + chosen.dataset.label + (added ? '\n' + added : '');
      comment.dispatchEvent(new Event('input', {bubbles: true}));
    });
  }

  document.addEventListener('click', function (e) {
    var option = e.target.closest('.choice-option');
    if (!option) return;
    var point = option.closest('.key-point');
    if (!point || !point.classList.contains('choice')) return;
    active = point;
    var options = Array.from(point.querySelectorAll('.choice-option'));
    var pick = options[+point.querySelector('.choice-options').dataset.pick];
    var words = point.querySelector('.choice-words');
    var comment = point.querySelector('textarea.comment');
    options.forEach(function (o) { o.setAttribute('aria-pressed', String(o === option)); });
    var box = words.closest('.comment-box');
    box.hidden = option === pick;
    box.style.display = box.hidden ? '' : 'flex';
    var added = words.value.trim();
    comment.value = option === pick ? '' : 'Chose: ' + option.dataset.label + (added ? '\n' + added : '');
    comment.dispatchEvent(new Event('input', {bubbles: true}));
    window.updateReview && window.updateReview();
  });

  document.addEventListener('comments-restored', function () {
    var points = Array.from(document.querySelectorAll('.key-point.choice'));
    for (var i = 0; i < points.length; i++) {
      var point = points[i];
      var options = Array.from(point.querySelectorAll('.choice-option'));
      var pick = options[+point.querySelector('.choice-options').dataset.pick];
      var comment = point.querySelector('textarea.comment');
      var words = point.querySelector('.choice-words');
      if (!comment.value) continue;
      var option = options.find(function (o) {
        return o !== pick && (comment.value + '\n').startsWith('Chose: ' + o.dataset.label + '\n');
      });
      if (!option) {
        // stored comment doesn't match any option: clear the box and reset to the pick
        comment.value = '';
        comment.dispatchEvent(new Event('input', {bubbles: true}));
        var box = words.closest('.comment-box');
        box.hidden = true;
        box.style.display = 'none';
        options.forEach(function (o) { o.setAttribute('aria-pressed', String(o === pick)); });
        active = point;
        window.updateReview && window.updateReview();
        continue;
      }
      words.value = comment.value.slice(('Chose: ' + option.dataset.label + '\n').length);
      active = point;
      options.forEach(function (o) { o.setAttribute('aria-pressed', String(o === option)); });
      var box = words.closest('.comment-box');
      box.hidden = option === pick;
      box.style.display = box.hidden ? '' : 'flex';
      var added = words.value.trim();
      comment.value = 'Chose: ' + option.dataset.label + (added ? '\n' + added : '');
      comment.dispatchEvent(new Event('input', {bubbles: true}));
      window.updateReview && window.updateReview();
    }
  });

  document.querySelectorAll('.key-point.choice').forEach(findChoice);
})();
