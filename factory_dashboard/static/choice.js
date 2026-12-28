// F67 D4, F459: a choice. What is chosen becomes the point's comment, "Chose: <label>" and on the
// next line what the owner adds, in its textarea.comment. The input event tells the count, the
// deck's dot and the tab's kept comments (deck.js), as typing does. On a proposal (.key-point)
// the lead's pick starts pressed and pressing it again empties the comment. On a thread's
// question (.point) nothing starts pressed, the pick is an answer like any other, a second tap
// takes it back, and words alone are the comment. Listeners sit on the document, as a thread's
// conversation is redrawn in place.
(function () {
  var POINTS = '.key-point.choice, .point.choice';

  function parts(point) {
    var options = Array.from(point.querySelectorAll('.choice-option'));
    var thread = point.classList.contains('point');
    return {
      options: options,
      thread: thread,
      pick: thread ? null : options[+point.querySelector('.choice-options').dataset.pick],
      words: point.querySelector('.choice-words'),
      comment: point.querySelector('textarea.comment')
    };
  }

  function press(options, option) {
    options.forEach(function (o) { o.setAttribute('aria-pressed', String(o === option)); });
  }

  // the proposal's words box shows only off the pick; a thread's is its Comment… fold
  function showWords(p, option) {
    if (p.thread) return;
    var box = p.words.closest('.comment-box');
    box.hidden = option === p.pick;
    box.style.display = box.hidden ? '' : 'flex';
  }

  // the comment made from the pressed option and the words
  function answer(p) {
    var chosen = p.options.find(function (o) { return o.getAttribute('aria-pressed') === 'true'; });
    var added = p.words.value.trim();
    if (!chosen && !p.thread) return; // a sent proposal's: nothing to make it from
    if (!chosen) p.comment.value = p.words.value;
    else if (chosen === p.pick) p.comment.value = '';
    else p.comment.value = 'Chose: ' + chosen.dataset.label + (added ? '\n' + added : '');
    p.comment.dispatchEvent(new Event('input', {bubbles: true}));
  }

  document.addEventListener('input', function (e) {
    if (!e.target.matches('.choice-words')) return;
    answer(parts(e.target.closest(POINTS)));
  });

  document.addEventListener('click', function (e) {
    var option = e.target.closest('.choice-option');
    var point = option && option.closest(POINTS);
    if (!point) return;
    var p = parts(point);
    var taken = p.thread && option.getAttribute('aria-pressed') === 'true';
    press(p.options, taken ? null : option);
    showWords(p, option);
    answer(p);
    window.updateReview && window.updateReview();
  });

  // the tab's kept comments are back in their boxes (deck.js): press and fill what they say
  document.addEventListener('comments-restored', function () {
    document.querySelectorAll(POINTS).forEach(function (point) {
      var p = parts(point);
      if (!p.comment || !p.comment.value) return;
      var option = p.options.find(function (o) {
        return o !== p.pick && (p.comment.value + '\n').startsWith('Chose: ' + o.dataset.label + '\n');
      });
      if (p.thread) {
        var words = option
          ? p.comment.value.slice(('Chose: ' + option.dataset.label + '\n').length)
          : p.comment.value;
        press(p.options, option);
        if (words && !p.words.value) {
          p.words.value = words;
          p.words.closest('details').open = true;
        }
        return;
      }
      if (option) {
        p.words.value = p.comment.value.slice(('Chose: ' + option.dataset.label + '\n').length);
      } else {
        // the kept comment matches no option: empty it and go back to the pick
        p.comment.value = '';
        p.comment.dispatchEvent(new Event('input', {bubbles: true}));
        option = p.pick;
      }
      press(p.options, option);
      showWords(p, option);
      if (option !== p.pick) answer(p);
      window.updateReview && window.updateReview();
    });
  });
})();
