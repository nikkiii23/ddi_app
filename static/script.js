/* ============================================================
   Polypharmacy Risk Checker — Frontend Logic
   ============================================================ */

$(function () {

  // ── DARK MODE TOGGLE ────────────────────────────────────
  const themeToggle = $('#theme-toggle');
  if (localStorage.getItem('theme') === 'dark' || 
      (!localStorage.getItem('theme') && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
    $('body').addClass('dark-mode');
  }
  themeToggle.on('click', function() {
    $('body').toggleClass('dark-mode');
    localStorage.setItem('theme', $('body').hasClass('dark-mode') ? 'dark' : 'light');
  });

  // ── INITIALISE SELECT2 ──────────────────────────────────
  $('#drug-select').select2({
    theme: 'bootstrap-5',
    placeholder: 'Search and select drugs...',
    allowClear: true,
    multiple: true,
    minimumInputLength: 0,
    maximumSelectionLength: 10,
    ajax: {
      url: '/api/drugs',
      dataType: 'json',
      delay: 200,
      data: function (params) {
        return {
          category: $('#category-select').val(),
          q: params.term || '',
        };
      },
      processResults: function (data) {
        // Filter client-side by search term for snappiness
        const q = ($('#drug-select').data('select2') &&
                    $('#drug-select').data('select2').$dropdown
                    ? '' : '').toLowerCase();
        return { results: data };
      },
      cache: true,
    },
  });

  // ── CATEGORY CHANGE (Optional filter—refreshes dropdown but keeps selections) ──
  $('#category-select').on('change', function () {
    // Refresh the dropdown to show drugs from new category
    // but DO NOT clear the selected drugs
    $('#drug-select').select2('open');
  });

  // ── DRUG COUNT FEEDBACK ─────────────────────────────────
  $('#drug-select').on('change', function () {
    const count = $(this).val() ? $(this).val().length : 0;
    const msg = $('#drug-count-msg');
    if (count === 0) {
      msg.text('').removeClass();
    } else if (count < 2) {
      msg.text(`${count} selected — need at least 2`).removeClass().addClass('form-text text-warning');
    } else if (count > 10) {
      msg.text(`${count} selected — maximum 10`).removeClass().addClass('form-text text-danger');
    } else {
      msg.text(`${count} drug${count > 1 ? 's' : ''} selected ✓`).removeClass().addClass('form-text text-success');
    }
    updateAnalyzeBtn();
  });

  function updateAnalyzeBtn() {
    const count = ($('#drug-select').val() || []).length;
    $('#analyze-btn').prop('disabled', !(count >= 2 && count <= 10));
  }

  // ── FORM SUBMIT ─────────────────────────────────────────
  $('#ddi-form').on('submit', function (e) {
    e.preventDefault();
    const drugs = $('#drug-select').val() || [];

    if (drugs.length < 2) {
      showError('Please select at least 2 drugs.');
      return;
    }
    if (drugs.length > 10) {
      showError('Please select at most 10 drugs.');
      return;
    }

    setLoading(true);
    hideResults();
    hideError();

    $.ajax({
      url: '/api/analyze',
      method: 'POST',
      contentType: 'application/json',
      data: JSON.stringify({ drugs }),
      success: function (result) {
        setLoading(false);
        renderResults(result);
      },
      error: function (xhr) {
        setLoading(false);
        const msg = xhr.responseJSON ? xhr.responseJSON.error : 'Server error. Please try again.';
        showError(msg);
      },
    });
  });

  // ── RESET ───────────────────────────────────────────────
  $('#reset-btn').on('click', function () {
    $('#category-select').val('').trigger('change');
    $('#drug-select').val(null).trigger('change');
    $('#drug-select').find('option').remove();
    $('#drug-count-msg').text('');
    updateAnalyzeBtn();
    hideResults();
    hideError();
  });

  // ── RENDER RESULTS ──────────────────────────────────────
  function renderResults(r) {
    const $results = $('#results');

    // Overall Risk
    const riskIcons = { HIGH: '🔴', MODERATE: '🟡', LOW: '🟢' };
    const icon = riskIcons[r.overall_label] || '⚪';
    $('#overall-risk-badge')
      .html(`${icon} ${r.overall_label}`)
      .attr('class', `risk-badge-large risk-${r.overall_label}`);
    // Don't show the composite score - it's confusing
    $('#overall-score-text').text('');

    // Pairwise Table
    const tbody = $('#pairwise-body').empty();
    r.pairwise.forEach(p => {
      const fillWidth = Math.round(p.score * 100);
      tbody.append(`
        <tr>
          <td class="fw-semibold">${escHtml(p.drug1)}</td>
          <td class="fw-semibold">${escHtml(p.drug2)}</td>
          <td><span class="risk-pill pill-${p.risk}">${p.risk}</span></td>
          <td>
            <div class="score-bar-wrap">
              <div class="score-bar">
                <div class="score-fill score-fill-${p.risk}" style="width:${fillWidth}%"></div>
              </div>
              <span class="score-text">${p.score.toFixed(3)}</span>
            </div>
          </td>
        </tr>
      `);
    });

    // Elements for logical flow
    const $problemSection = $('#problem-section');
    const $problemDrugsList = $('#problem-drugs-list');
    const $altReplaceSection = $('#alternative-replace-section');
    const $altReplaceContent = $('#alternative-replace-content').empty();
    const $altNewSection = $('#alternative-new-section');
    const $altNewContent = $('#alternative-new-content').empty();
    const $noteSection = $('#note-section');

    // ── CONDITIONAL DISPLAY BASED ON RISK ──
    if (r.overall_label === 'LOW') {
      $problemSection.addClass('d-none');
      $altReplaceSection.addClass('d-none');
      $altNewSection.addClass('d-none');
      $noteSection.removeClass('d-none alert-info alert-danger').addClass('alert-success').html('✅ The selected combinations are already safe to use. No replacements needed.');
    } else {
      // Not LOW risk: Show problems and alternatives if available
      $noteSection.removeClass('alert-success').addClass('alert-info');
      
      // 4. Problem Drugs
      if (r.problem_drugs && r.problem_drugs.length > 0) {
        let probHtml = '<div class="d-flex flex-wrap gap-3">';
        r.problem_drugs.forEach(d => {
          const brands = d.brands ? `<div class="brands mt-1">Brands: ${escHtml(d.brands)}</div>` : '';
          probHtml += `
            <div class="drug-chip chip-high">
              <div class="generic">⚠️ ${escHtml(d.generic)}</div>
              <div class="category mt-1">${escHtml(d.category)}</div>
              ${brands}
            </div>
          `;
        });
        probHtml += '</div>';
        $problemDrugsList.html(probHtml);
        $problemSection.removeClass('d-none');
      } else {
        $problemSection.addClass('d-none');
      }

      // 5. Safer Alternative
      if (r.suggested_alternative) {
        // Replace Section
        let replaceHtml = '';
        const replacedArr = Array.isArray(r.replaced_drug) ? r.replaced_drug : [r.replaced_drug];
        const altsArr = Array.isArray(r.alt_enriched) ? r.alt_enriched : [r.alt_enriched];

        replacedArr.forEach((old, idx) => {
          const newAlt = altsArr[idx] || {};
          const currAltName = newAlt.generic ? escHtml(newAlt.generic) : '';
          
          if (idx === 0) {
            replaceHtml += `
              <div class="alt-replace-row">
                <span class="alt-old">${escHtml(old)}</span>
                <span class="alt-arrow">→</span>
                <span class="alt-new">${currAltName}</span>
              </div>
            `;
          } else {
            const prevAltName = altsArr[idx-1] ? escHtml(altsArr[idx-1].generic) : '';
            replaceHtml += `
              <div class="alt-replace-row mt-2">
                <span class="alt-new">${prevAltName}</span>
                <span class="mx-1 fw-bold text-secondary">+</span>
                <span class="alt-new">${currAltName}</span>
                <span class="ms-2">(<span class="alt-old">${escHtml(old)}</span>)</span>
                <span class="ms-2 text-success fw-bold fs-5">✓</span>
              </div>
            `;
          }
        });

        $altReplaceContent.html(replaceHtml);

        // New Recommendation Section
        let comboHtml = '';
        if (r.new_combination && r.new_combination.length > 0) {
          comboHtml += '<ul class="new-combo-list">';
          r.new_combination.forEach(d => {
            const b = d.brands ? ` <span class="text-muted small">(${escHtml(d.brands)})</span>` : '';
            comboHtml += `<li><strong>${escHtml(d.generic)}</strong>${b}</li>`;
          });
          comboHtml += '</ul>';
        }

        let scoreHtml = '';
        if (r.alternative_score !== null) {
          let altLevel = 'LOW';
          let altClass = 'text-success';
          if (r.alternative_score > 0.8) { altLevel = 'HIGH'; altClass = 'text-danger'; }
          else if (r.alternative_score >= 0.4) { altLevel = 'MODERATE'; altClass = 'text-mod'; }
          
          scoreHtml = `<div class="alt-score mt-3">Recommended combination risk level: <strong class="${altClass}">${altLevel}</strong></div>`;
        }

        $altNewContent.html(`
          <div class="combo-card">
            ${comboHtml}
            ${scoreHtml}
          </div>
        `);
        
        $altReplaceSection.removeClass('d-none');
        $altNewSection.removeClass('d-none');
        $noteSection.addClass('d-none');
      } else {
        $altReplaceSection.addClass('d-none');
        $altNewSection.addClass('d-none');
        if (r.note) {
          $noteSection.removeClass('d-none').text(r.note);
        } else {
          $noteSection.addClass('d-none');
        }
      }
    }

    $results.removeClass('d-none');
    $('#disclaimer-footer').removeClass('d-none');
    $results[0].scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ── HELPERS ─────────────────────────────────────────────
  function setLoading(on) {
    $('#btn-text').text(on ? 'Analysing…' : 'Analyse Interactions');
    $('#btn-spinner').toggleClass('d-none', !on);
    $('#analyze-btn').prop('disabled', on);
  }

  function showError(msg) {
    $('#error-box').text(msg).removeClass('d-none');
  }
  function hideError() {
    $('#error-box').addClass('d-none');
  }
  function hideResults() {
    $('#results').addClass('d-none');
    $('#problem-section').addClass('d-none');
    $('#alternative-replace-section').addClass('d-none');
    $('#alternative-new-section').addClass('d-none');
    $('#note-section').addClass('d-none');
  }
  function escHtml(str) {
    if (str == null) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

});
