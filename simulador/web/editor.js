// Editor de código simples: numeração, cores de Python, recuo automático.
const PALAVRAS = 'False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' ');
const PYTHON = new RegExp([
  '(#[^\\n]*)',
  '((?:\\b[rbfuRBFU]{1,2})?(?:"""[\\s\\S]*?(?:"""|$)|\'\'\'[\\s\\S]*?(?:\'\'\'|$)|"(?:\\\\.|[^"\\\\\\n])*"?|\'(?:\\\\.|[^\'\\\\\\n])*\'?))',
  `\\b(${PALAVRAS.join('|')})\\b`,
  '\\b(\\d[\\d_.]*(?:e[+-]?\\d+)?)\\b',
].join('|'), 'g');
const OUTROS = /(#[^\n]*)|("(?:\\.|[^"\\\n])*")|^(\s*[\w-]+)(?=:)|\b(\d[\d.]*)\b/gm;
const escapar = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

export class Editor {
  constructor(aoMudar) {
    this.area = document.getElementById('texto');
    this.cores = document.getElementById('cores');
    this.numeros = document.getElementById('numeros');
    this.python = true;
    this.area.addEventListener('input', () => { this.pintar(); aoMudar(); });
    this.area.addEventListener('scroll', () => this._rolar());
    this.area.addEventListener('keydown', ev => this._tecla(ev));
  }

  get texto() { return this.area.value; }

  abrir(texto, python) {
    this.python = python;
    this.area.value = texto;
    this.area.scrollTop = this.area.scrollLeft = 0;
    this.area.setSelectionRange(0, 0);
    this.pintar();
  }

  pintar() {
    const texto = this.area.value, classes = ['c', 's', 'k', 'n'];
    let html = '', fim = 0;
    for (const m of texto.matchAll(this.python ? PYTHON : OUTROS)) {
      const i = m.slice(1).findIndex(g => g !== undefined);
      html += escapar(texto.slice(fim, m.index)) + `<span class="${classes[i]}">${escapar(m[0])}</span>`;
      fim = m.index + m[0].length;
    }
    this.cores.innerHTML = html + escapar(texto.slice(fim)) + '\n';
    this.numeros.textContent = Array.from({ length: texto.split('\n').length }, (_, i) => i + 1).join('\n') + '\n';
    this._rolar();
  }

  _rolar() {
    // transform, e não scroll: a barra de rolagem da área de texto muda o quanto cada um pode rolar
    this.cores.style.transform = `translate(${-this.area.scrollLeft}px, ${-this.area.scrollTop}px)`;
    this.cores.style.overflow = 'visible';
    this.numeros.scrollTop = this.area.scrollTop;
  }

  _tecla(ev) {
    const a = this.area, { selectionStart: i, selectionEnd: f, value: v } = a;
    const linha = v.lastIndexOf('\n', i - 1) + 1;
    // execCommand mantém o desfazer (Ctrl+Z) funcionando
    const inserir = t => document.execCommand('insertText', false, t);
    if (ev.key === 'Escape') this.sair = true;          // Esc e Tab: sai do editor pelo teclado
    else if (ev.key === 'Tab' && !this.sair && !ev.ctrlKey && !ev.altKey) {
      ev.preventDefault();
      if (i === f && !ev.shiftKey) return inserir(' '.repeat(4 - (i - linha) % 4));
      const bloco = v.slice(linha, f);
      const novo = ev.shiftKey ? bloco.replace(/^ {1,4}/gm, '') : bloco.replace(/^(?=.)/gm, '    ');
      a.setSelectionRange(linha, f);
      if (novo) inserir(novo); else document.execCommand('delete');
      a.setSelectionRange(i === f ? linha + novo.length : linha, linha + novo.length);
    } else if (ev.key === 'Enter' && !ev.ctrlKey && !ev.metaKey) {
      ev.preventDefault();
      const antes = v.slice(linha, i);
      inserir('\n' + antes.match(/^\s*/)[0] + (/:\s*(#.*)?$/.test(antes) ? '    ' : ''));
    } else if (ev.key !== 'Shift') this.sair = false;
  }
}
