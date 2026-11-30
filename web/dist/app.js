(() => {
  const $ = (id) => document.getElementById(id);
  let state = {
    encoded: null,
    fileB64: null,
    fileBytes: 0,
    presets: [],
  };

  // Tabs
  document.querySelectorAll('.segmented button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.segmented button').forEach((b) => b.setAttribute('aria-selected', 'false'));
      btn.setAttribute('aria-selected', 'true');
      const target = btn.dataset.tab;
      ['encode', 'channel', 'benchmark'].forEach((id) => {
        $('tab-' + id).hidden = id !== target;
      });
    });
  });

  // Live slider labels
  const bindRange = (id, outId, fmt) => {
    const el = $(id);
    const update = () => { $(outId).textContent = fmt(Number(el.value)); };
    el.addEventListener('input', update);
    update();
  };
  bindRange('redundancy', 'redundancy-val', (v) => v.toFixed(2) + '×');
  bindRange('sub-rate', 'sub-rate-val', (v) => (v * 100).toFixed(2) + '%');
  bindRange('drop-rate', 'drop-rate-val', (v) => Math.round(v * 100) + '%');
  bindRange('indel-rate', 'indel-rate-val', (v) => (v * 100).toFixed(2) + '%');

  $('scheme-select').addEventListener('change', (e) => {
    $('redundancy-wrap').style.opacity = e.target.value === 'fountain_rs' ? '1' : '0.35';
  });

  function updatePayloadBytes() {
    if (state.fileB64) {
      $('payload-bytes').textContent = `${state.fileBytes.toLocaleString()} B (文件)`;
    } else {
      const bytes = new TextEncoder().encode($('payload-input').value).length;
      $('payload-bytes').textContent = `${bytes.toLocaleString()} B`;
    }
  }
  $('payload-input').addEventListener('input', () => {
    state.fileB64 = null;
    updatePayloadBytes();
  });
  $('file-input').addEventListener('change', (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => {
      const b64 = String(reader.result).split(',')[1] || '';
      state.fileB64 = b64;
      state.fileBytes = f.size;
      $('payload-input').value = `[已载入二进制/文本文件] ${f.name} (${f.size} B)`;
      updatePayloadBytes();
    };
    reader.readAsDataURL(f);
  });

  function colorizeSeq(seq, mutPositions = null) {
    const posSet = mutPositions ? new Set(mutPositions) : null;
    let html = '';
    for (let i = 0; i < seq.length; i++) {
      const ch = seq[i];
      const cls = `b-${ch}`;
      if (posSet && posSet.has(i)) {
        html += `<span class="mut-hi">${ch}</span>`;
      } else {
        html += `<span class="${cls}">${ch}</span>`;
      }
    }
    return html;
  }

  function renderEncodeResult(data) {
    state.encoded = data;
    const a = data.analysis;
    $('kpi-oligos').textContent = a.oligo_count.toLocaleString();
    $('kpi-nt').textContent = `总碱基 ${a.total_nt.toLocaleString()} nt · 均长 ${a.mean_oligo_len} nt`;
    $('kpi-density').textContent = a.net_density_bits_per_nt.toFixed(3);
    $('kpi-gc').textContent = (a.gc_mean * 100).toFixed(1) + '%';
    $('kpi-gc-pass').textContent = `综合约束通过率 ${(a.overall_pass_rate * 100).toFixed(1)}%`;
    $('kpi-run').textContent = `${a.max_homopolymer} nt`;
    $('kpi-sha').textContent = data.roundtrip.sha256_match ? 'SHA-256 比特级一致 ✓' : '校验异常';
    $('kpi-entropy').textContent = `H = ${a.shannon_entropy.toFixed(4)} bits/nt`;

    // GC histogram
    const maxBin = Math.max(1, ...a.gc_histogram.map((b) => b.count));
    $('gc-chart').innerHTML = a.gc_histogram.map((b, idx) => {
      const h = Math.round((b.count / maxBin) * 100);
      const ideal = idx === 4 || idx === 5 ? ' ideal' : '';
      return `<div class="mini-bar-col" title="${b.range}: ${b.count} 条"><div class="mini-bar-fill${ideal}" style="height:${h}%"></div><span>${idx * 10}</span></div>`;
    }).join('');

    // Base bars
    const colors = { A: 'var(--base-a)', T: 'var(--base-t)', C: 'var(--base-c)', G: 'var(--base-g)' };
    $('base-bars').innerHTML = ['A', 'T', 'C', 'G'].map((b) => {
      const pct = ((a.base_composition[b] || 0) * 100).toFixed(1);
      return `<div class="base-bar-row"><span class="b-${b}">${b}</span><div class="base-track"><div class="base-fill" style="width:${pct}%;background:${colors[b]}"></div></div><span>${pct}%</span></div>`;
    }).join('');

    // Oligo list (first 40)
    const slice = data.oligos.slice(0, 40);
    $('oligo-list').innerHTML = slice.map((seq, idx) =>
      `<div class="oligo-item"><span class="oligo-idx">#${String(idx + 1).padStart(3, '0')}</span><div>${colorizeSeq(seq)}</div></div>`
    ).join('') + (data.oligos.length > 40 ? `<div class="empty-hint">仅预览前 40 条（共 ${data.oligos.length} 条，可点击「导出 FASTA」下载完整序列池）</div>` : '');

    $('btn-download-fasta').disabled = false;
  }

  async function doEncode() {
    $('encode-error').textContent = '';
    $('btn-encode').disabled = true;
    try {
      const body = {
        scheme: $('scheme-select').value,
        chunk_size: Number($('chunk-size').value),
        rs_nsym: Number($('rs-nsym').value),
        redundancy: Number($('redundancy').value),
        gc_min: Number($('gc-min').value) / 100,
        gc_max: Number($('gc-max').value) / 100,
        max_run: Number($('max-run').value),
        avoid_motifs: true,
        seed: 42,
      };
      if (state.fileB64) body.payload_b64 = state.fileB64;
      else body.text = $('payload-input').value;

      const r = await fetch('/api/encode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || '编码失败');
      renderEncodeResult(data);
    } catch (err) {
      $('encode-error').textContent = err.message;
    } finally {
      $('btn-encode').disabled = false;
    }
  }

  $('btn-encode').addEventListener('click', doEncode);
  $('btn-download-fasta').addEventListener('click', () => {
    if (!state.encoded) return;
    const blob = new Blob([state.encoded.fasta], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `helixcodec-${state.encoded.scheme}.fasta`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  // Noise simulation
  $('btn-simulate').addEventListener('click', async () => {
    $('sim-error').textContent = '';
    if (!state.encoded) {
      $('sim-error').textContent = '请先在「编解码实验室」执行编码生成 DNA 池。';
      return;
    }
    $('btn-simulate').disabled = true;
    try {
      const r = await fetch('/api/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          oligos: state.encoded.oligos,
          metadata: state.encoded.metadata,
          sub_rate: Number($('sub-rate').value),
          dropout_rate: Number($('drop-rate').value),
          indel_rate: Number($('indel-rate').value),
          seed: Number($('sim-seed').value),
        }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || '仿真失败');

      const ch = data.channel;
      const dec = data.decode;
      const banner = $('sim-banner');
      banner.className = 'card status-banner ' + (dec.success ? 'ok' : 'fail');
      banner.textContent = (dec.success ? '✓ 恢复成功：' : '✕ 恢复失败：') + dec.message;

      $('sim-surviving').textContent = `${ch.surviving_oligos} / ${ch.input_oligos}`;
      $('sim-dropped').textContent = `丢失 ${ch.dropped_oligos} 条`;
      $('sim-subs').textContent = `${ch.substitutions + ch.insertions + ch.deletions}`;
      $('sim-mutated').textContent = `受影响链 ${ch.mutated_oligos} 条`;
      $('sim-rs').textContent = `${dec.rs_corrected_bytes}`;
      $('sim-chunks').textContent = `${dec.recovered_chunks} / ${dec.total_chunks}`;
      $('sim-sha').textContent = dec.sha256_match ? 'SHA-256 严格一致 ✓' : 'SHA-256 未通过';
      $('sim-recovered').textContent = dec.recovered_text ?? (dec.success ? '[二进制载荷已比特级无损恢复]' : '[噪声超过当前纠错/冗余上限，未能重构完整载荷]');

      $('sim-diffs').innerHTML = ch.sample_diffs.length
        ? ch.sample_diffs.map((d) =>
            `<div class="oligo-item"><span class="oligo-idx">#${String(d.index).padStart(3, '0')}<br>${d.status === 'dropped' ? 'DROPPED' : 'MUTATED'}</span><div>${d.status === 'dropped' ? '<span class="muted">（该寡核苷酸链在 PCR/测序中丢失）</span>' : colorizeSeq(d.mutated, d.positions)}</div></div>`
          ).join('')
        : '<div class="empty-hint">本次仿真未产生丢链或碱基突变。</div>';
    } catch (err) {
      $('sim-error').textContent = err.message;
    } finally {
      $('btn-simulate').disabled = false;
    }
  });

  // Benchmark charts
  function renderLineChart(hostId, rows, xKey, xFmt) {
    const W = 540, H = 240, L = 44, R = 18, T = 18, B = 34;
    const iw = W - L - R, ih = H - T - B;
    const series = [
      { key: 'fountain_rs', label: 'DNA Fountain + RS', color: '#30d158' },
      { key: 'goldman_ternary', label: 'Goldman 三进制', color: '#5ac8fa' },
      { key: 'naive_2bit', label: '2-bit 基线', color: '#ff6961' },
    ];
    const x = (i) => L + (i / Math.max(1, rows.length - 1)) * iw;
    const y = (v) => T + ih - v * ih;
    let svg = `<svg viewBox="0 0 ${W} ${H}">`;
    [0, 0.25, 0.5, 0.75, 1].forEach((t) => {
      svg += `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" stroke="rgba(255,255,255,0.07)"/>`;
      svg += `<text x="${L - 8}" y="${y(t) + 4}" text-anchor="end" fill="rgba(235,235,245,0.5)" font-size="10" font-family="monospace">${Math.round(t * 100)}%</text>`;
    });
    rows.forEach((r, i) => {
      svg += `<text x="${x(i)}" y="${H - 12}" text-anchor="middle" fill="rgba(235,235,245,0.55)" font-size="10" font-family="monospace">${xFmt(r[xKey])}</text>`;
    });
    series.forEach((s) => {
      const d = rows.map((r, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(r[s.key]).toFixed(1)}`).join(' ');
      svg += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2.2"/>`;
      rows.forEach((r, i) => {
        svg += `<circle cx="${x(i).toFixed(1)}" cy="${y(r[s.key]).toFixed(1)}" r="3.2" fill="${s.color}"/>`;
      });
    });
    // Legend
    series.forEach((s, idx) => {
      const lx = L + idx * 165;
      svg += `<rect x="${lx}" y="2" width="10" height="3" rx="1.5" fill="${s.color}"/>`;
      svg += `<text x="${lx + 15}" y="6" fill="rgba(245,245,247,0.8)" font-size="10">${s.label}</text>`;
    });
    svg += '</svg>';
    $(hostId).innerHTML = svg;
  }

  $('btn-benchmark').addEventListener('click', async () => {
    $('btn-benchmark').disabled = true;
    $('bm-meta').textContent = '正在运行蒙特卡洛实验…';
    try {
      const r = await fetch('/api/benchmark', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chunk_size: 32, trials: Number($('bm-trials').value) || 12, seed: 202612 }),
      });
      const data = await r.json();
      $('bm-meta').textContent = `载荷 ${data.payload_bytes} B · 每点 ${data.trials_per_point} 次重复 · Seed ${data.seed}`;
      $('bm-table-body').innerHTML = data.summary.map((s) => `
        <tr>
          <td>${s.label}</td>
          <td>${s.rs_nsym} B</td>
          <td>${s.redundancy.toFixed(2)}×</td>
          <td>${s.net_density_bits_per_nt.toFixed(4)}</td>
          <td>${(s.gc_mean * 100).toFixed(2)}%</td>
          <td>${(s.gc_pass_rate * 100).toFixed(1)}%</td>
          <td>${s.max_homopolymer} nt</td>
          <td>${(s.overall_pass_rate * 100).toFixed(1)}%</td>
          <td>${s.shannon_entropy.toFixed(4)}</td>
        </tr>`).join('');
      renderLineChart('chart-sub', data.substitution_sweep, 'sub_rate', (v) => (v * 100).toFixed(1) + '%');
      renderLineChart('chart-drop', data.dropout_sweep, 'dropout_rate', (v) => Math.round(v * 100) + '%');
    } finally {
      $('btn-benchmark').disabled = false;
    }
  });

  // Load presets & run initial encode
  fetch('/api/presets').then((r) => r.json()).then((d) => {
    state.presets = d.presets || [];
    $('preset-select').innerHTML = state.presets.map((p) => `<option value="${p.id}">${p.title}</option>`).join('');
    if (state.presets[0]) {
      $('payload-input').value = state.presets[0].text;
      updatePayloadBytes();
      doEncode();
    }
  });
  $('preset-select').addEventListener('change', (e) => {
    const found = state.presets.find((p) => p.id === e.target.value);
    if (found) {
      state.fileB64 = null;
      $('payload-input').value = found.text;
      updatePayloadBytes();
      doEncode();
    }
  });
})();
