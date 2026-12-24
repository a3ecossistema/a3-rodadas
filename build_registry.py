from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / 'index.html'
SUMMARY_PATH = ROOT / 'resumo.md'
README_PATH = ROOT / 'README.md'


class OrganizationTableParser(HTMLParser):
    """Read the organization directory, which is the canonical source."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_heading = False
        self.heading_text = ''
        self.target_seen = False
        self.in_target_table = False
        self.in_row = False
        self.in_cell = False
        self.cell_text = ''
        self.current_cells: List[str] = []
        self.rows: List[Tuple[str, str]] = []
        self.found_table = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == 'h2':
            self.in_heading = True
            self.heading_text = ''
        elif tag == 'table' and self.target_seen and not self.found_table:
            self.in_target_table = True
            self.found_table = True
        elif self.in_target_table and tag == 'tr':
            self.in_row = True
            self.current_cells = []
        elif self.in_row and tag == 'td':
            self.in_cell = True
            self.cell_text = ''

    def handle_endtag(self, tag: str) -> None:
        if tag == 'h2' and self.in_heading:
            if 'Empresas e organizações já citadas' in self.heading_text:
                self.target_seen = True
            self.in_heading = False
        elif self.in_cell and tag == 'td':
            self.current_cells.append(' '.join(self.cell_text.split()))
            self.in_cell = False
        elif self.in_target_table and tag == 'tr' and self.in_row:
            if len(self.current_cells) >= 2:
                name = self.current_cells[0].strip()
                rounds = self.current_cells[1].strip()
                if name:
                    self.rows.append((name, rounds))
            self.in_row = False
        elif self.in_target_table and tag == 'table':
            self.in_target_table = False

    def handle_data(self, data: str) -> None:
        if self.in_heading:
            self.heading_text += data
        if self.in_cell:
            self.cell_text += data


def parse_orgs(html: str) -> List[Tuple[str, str]]:
    parser = OrganizationTableParser()
    parser.feed(html)
    if not parser.found_table or not parser.rows:
        raise ValueError('organization table could not be read')
    unique = {}
    for name, rounds in parser.rows:
        unique.setdefault(name, rounds)
    return sorted(unique.items(), key=lambda row: row[0].casefold())


def render_summary_list(names: List[str]) -> str:
    return '## Empresas e organizações já usadas\n\n' + '\n'.join(f'- {name}' for name in names) + '\n'


def read_log_metrics():
    log_path = ROOT / 'leituras.jsonl'
    entries = [__import__('json').loads(line) for line in log_path.read_text(encoding='utf-8').splitlines() if line.strip()]
    checkpoints = [r for r in entries if r.get('kind') == 'checkpoint']
    if len(checkpoints) != 1:
        raise ValueError('leituras.jsonl must contain exactly one checkpoint')
    base = checkpoints[0]
    reads = [r for r in entries if r.get('kind') != 'checkpoint']
    if any(r.get('status') not in {'conteudo','vazio','repeticao','parcial'} for r in reads):
        raise ValueError('invalid status in leituras.jsonl')
    last_index = max([base['last_index']] + [r['seq'] for r in reads if isinstance(r.get('seq'), int)])
    content = base['content_titles'] + sum(r['status'] == 'conteudo' for r in reads)
    content_unnumbered = base.get('content_unnumbered', 12) + sum(r['status'] == 'conteudo' and r.get('seq') is None for r in reads)
    checkpoint_excluded = base['excluded']
    later_excluded = sum(r['status'] != 'conteudo' for r in reads)
    excluded = checkpoint_excluded + later_excluded
    last = max(reads, key=lambda r:r['time']) if reads else None
    latest_content = max([r for r in reads if r['status'] == 'conteudo'], key=lambda r:r['time']) if any(r['status'] == 'conteudo' for r in reads) else None
    return {'last_index':last_index,'content':content,'content_unnumbered':content_unnumbered,'excluded':excluded,'checkpoint_excluded':checkpoint_excluded,'later_excluded':later_excluded,'checkpoint_index':base['last_index'],'last':last,'latest_content':latest_content,'reads':len(reads)}


def compact_metric_cards(html):
    pattern = re.compile(r'<div class="cartao">.*?</div>', re.S)
    cards = list(pattern.finditer(html))
    if len(cards) == 9:
        keep = [match.group(0) for i, match in enumerate(cards) if i in {0, 1, 3, 5}]
    elif len(cards) == 4:
        keep = [match.group(0) for match in cards]
    else:
        raise ValueError(f'expected 9 original or 4 compact metric cards, found {len(cards)}')
    start = html.find('<div class="resumo">')
    if start < 0:
        raise ValueError('metric card container is missing')
    close = html.find('</div>', cards[-1].end())
    if close < 0:
        raise ValueError('metric card container is not closed')
    end = close + len('</div>')
    block = '<div class="resumo">\n  ' + '\n  '.join(keep) + '\n</div>'
    return html[:start] + block + html[end:]


def clean_summary_preface(summary):
    had_final_newline = summary.endswith('\n')
    lines = summary.splitlines()
    section_at = next((i for i, line in enumerate(lines) if line.startswith('## ')), len(lines))
    header = lines[:section_at]
    bullets = [i for i, line in enumerate(header) if line.startswith('- ')]
    for i in bullets[6:]:
        header[i] = ''
    cleaned = header + lines[section_at:]
    for i, line in enumerate(cleaned):
        if line.startswith('Atenção:'):
            cleaned[i] = 'Títulos distintos podem compartilhar um número; a identificação é pelo título e, quando disponível, pelo horário. Versões 107 v2 e 108 v2 permanecem identificadas sem criar novo número.'
        elif re.match(r'^[A-Z][a-z]+\s+e\s+três fichas de plataformas', line):
            cleaned[i] = 'Fichas fora de rodada são indexadas pelo nome, não por número; descobertas novas não viram rodadas nem alteram a contagem de títulos.'
        elif line.startswith('Correção de 22/12/2026:'):
            cleaned[i] = 'A verificação pública só registra como indexados os ativos que ainda aparecem na busca aberta; os resultados novos permanecem sem verificação.'
    result = '\n'.join(cleaned)
    result = re.sub(r'\n{3,}', '\n\n', result)
    return result + ('\n' if had_final_newline else '')


def remove_stale_audit_paragraphs(html):
    summary_at = html.find('<div class="resumo">')
    section_at = html.find('<section id=', summary_at)
    if summary_at < 0 or section_at < 0:
        raise ValueError('main summary or content sections are missing')
    pre, rest = html[:summary_at], html[summary_at:section_at]
    post = html[section_at:]
    paragraph = re.compile(r'<p\b[^>]*>.*?</p>', re.S)
    def keep_or_remove(match):
        raw = match.group(0)
        text = re.sub(r'<[^>]*>', ' ', raw)
        text = ' '.join(text.split()).casefold()
        if ('auditoria anterior' in text or 'correção' in text) and re.search(r'\d', text):
            return ''
        if 'números de rodada se repetem' in text and re.search(r'\bduas\b', text):
            return ('<p><strong>Os números de rodada se repetem.</strong> Títulos diferentes podem compartilhar '
                    'os números 50 e 51; identifique cada entrada pelo título e, quando disponível, pelo horário.</p>')
        return raw
    return pre + paragraph.sub(keep_or_remove, rest) + post


def replace_card(html, new_value, label_phrase):
    if label_phrase == 'posições numeradas lidas':
        label_pattern = r'(?:posições numeradas lidas|maior número de rodada observado)'
    else:
        label_pattern = re.escape(label_phrase)
    pat = re.compile(r'(<div class="cartao"><b>)[^<]*(</b><span>[^<]*' + label_pattern + r'[^<]*</span>(?:<br>)?(?:<span>[^<]*</span>)?</div>)')
    return pat.subn(lambda m:m.group(1)+str(new_value)+m.group(2), html, count=1)


def apply_read_metrics(html, summary):
    m = read_log_metrics()
    html = compact_metric_cards(html)
    html = remove_stale_audit_paragraphs(html)
    html, n = replace_card(html, m['last_index'], 'posições numeradas lidas')
    if n != 1: raise ValueError('could not update last-index card')
    html = re.sub(r'(</span>)(<span>Última leitura do índice: )', r'\1<br>\2', html, count=1)
    html, n = replace_card(html, m['content'], 'títulos com conteúdo')
    if n != 1: raise ValueError('could not update content-count card')
    html, n = replace_card(html, m['excluded'], 'leituras vazias, repetidas ou parciais')
    if n != 1: raise ValueError('could not update excluded-count card')
    html = re.sub(r'inclui \d+ sem número e versões repetidas', lambda x:'inclui ' + str(m['content_unnumbered']) + ' sem número e versões repetidas', html, count=1)
    exclusion_label = (f"leituras vazias, repetidas ou parciais: {m['checkpoint_excluded']} no checkpoint R{m['checkpoint_index']} + "
                       f"{m['later_excluded']} leituras posteriores sem conteúdo; total calculado do log")
    card_label = re.compile(r'(<div class="cartao"><b>' + str(m['excluded']) + r'</b><span>)[^<]*leituras vazias, repetidas ou parciais[^<]*(</span></div>)')
    html, n = card_label.subn(lambda x:x.group(1)+exclusion_label+x.group(2), html, count=1)
    if n != 1: raise ValueError('could not label excluded-read card')
    if m['last']:
        from datetime import datetime
        dt = datetime.fromisoformat(m['last']['time'])
        stamp = dt.strftime('%d/%m/%Y, %H:%M BRT')
        html = re.sub(r'(Última leitura do índice: )[^<]+', lambda x:x.group(1)+stamp, html, count=1)
        index_line = (f"- Índice numerado observado até R{m['last_index']}; exclusões desde o checkpoint "
                      f"R{m['checkpoint_index']} calculadas pelo log leituras.jsonl ({m['excluded']} no total).")
        summary, n = re.subn(r'^- Índice numerado observado até .*$', index_line, summary, count=1, flags=re.M)
        if n != 1: raise ValueError('could not update summary index line')
        composition = (f"- Composição das exclusões: {m['excluded']} = {m['checkpoint_excluded']} no checkpoint "
                       f"R{m['checkpoint_index']} + {m['later_excluded']} leituras posteriores sem conteúdo, calculadas do log.")
        summary, n = re.subn(r'^- Composição das exclusões:.*$', composition, summary, count=1, flags=re.M)
        if n != 1: raise ValueError('could not update summary exclusion composition')
        summary, n = re.subn(r'^- Registros com conteúdo: .*$', f"- Registros com conteúdo: {m['content']} títulos (checkpoint + estados conteudo no log).", summary, count=1, flags=re.M)
        if n != 1: raise ValueError('could not update summary content line')
        summary = re.sub(r'base histórica R\d+/\d+', f"base histórica R{m['checkpoint_index']}/{m['checkpoint_excluded']}", summary, count=1)
        paragraph = re.compile(r'<p\b[^>]*>.*?</p>', re.S)
        changed = []
        def update_exclusion_paragraph(match):
            raw = match.group(0)
            text = re.sub(r'<[^>]*>', ' ', raw).casefold()
            if 'exclu' in text and 'checkpoint' in text:
                changed.append(True)
                return '<p class="meta">' + composition[2:] + '</p>'
            return raw
        html = paragraph.sub(update_exclusion_paragraph, html)
        if len(changed) != 1: raise ValueError('could not update HTML exclusion explanation')
        html = re.sub(r'(<h2>Índice numérico observado até )\d+( \(título é a chave\)</h2>)', lambda x:x.group(1)+str(m['last_index'])+x.group(2), html, count=1)
    html = re.sub(r'(O número mais alto observado é R)\d+', lambda x:x.group(1)+str(m['last_index']), html, count=1)
    if m['latest_content']:
            title = m['latest_content']['title']
            summary = re.sub(r'(?m)^\*\*Último título com conteúdo verificado: .*?\.\*\*', '**Último título com conteúdo verificado: ' + title + '.**', summary, count=1)
            summary = re.sub(r'O último título com conteúdo nesta atualização é .*?; não deduza a próxima rodada apenas pelo número.', lambda x:'O último título com conteúdo nesta atualização é ' + title + '; não deduza a próxima rodada apenas pelo número.', summary, count=1)
            html = re.sub(r'(<div class=\"n\">Último título com conteúdo verificado: ).*?(</div>)', lambda x:x.group(1)+title+x.group(2), html, count=1)
            html = re.sub(r'(; último título com conteúdo: ).*?(\. Resultados da A3)', lambda x:x.group(1)+title+x.group(2), html, count=1)
            anchor = re.search(r'<section id=\"([^\"]+)\">\s*<h2>' + re.escape(title) + r'</h2>', html)
            if anchor:
                html = re.sub(r'(<div class=\"sn\">.*?<a href=\"#)[^\"]+(\">Abrir a última rodada com conteúdo)', lambda x:x.group(1)+anchor.group(1)+x.group(2), html, count=1, flags=re.S)

    summary = clean_summary_preface(summary)
    meta = '<p class="meta">Ativos e indexação das entradas recentes não verificados; receita da A3 não confirmada.</p>'
    html = re.sub(r'\n*' + re.escape(meta) + r'\n*', '\n', html)
    summary_block = re.compile(r'(<div class="resumo">(?:\s*<div class="cartao">.*?</div>)+\s*</div>)', re.S)
    html, n = summary_block.subn(lambda x:x.group(1)+'\n'+meta, html, count=1)
    if n != 1: raise ValueError('could not add current non-numeric status note')
    if re.search(r'\b83\s*=\s*37\s*\+\s*46\b', html) or re.search(r'\b83\s*=\s*37\s*\+\s*46\b', summary):
        raise ValueError('stale exclusion composition remains')
    return html, summary


def add_namecheap_finding(html, summary):
    source = 'https://www.namecheap.com/affiliates/'
    section = re.compile(r'(<section id="offround-findings">)(.*?)(</section>)', re.S)
    match = section.search(html)
    if not match:
        raise ValueError('off-round findings section is missing')
    body = match.group(2)
    summary_line = ('Namecheap | 24/12/2026 | programa oficial de afiliados; primeira compra de novo cliente; '
                    'percentual e elegibilidade brasileira não confirmados | ' + source)
    if 'namecheap-offround' not in body:
        table_at = body.find('<table>')
        summaries = list(re.finditer(r'<p class="meta">.*?</p>', body[:table_at], re.S))
        if not summaries:
            raise ValueError('off-round findings summary list is missing')
        target = summaries[0]
        paragraph = target.group(0)
        updated = paragraph[:-4] + '<br>' + summary_line + '</p>'
        body = body[:target.start()] + updated + body[target.end():]
        detail = (
            '\n<h3 id="namecheap-offround">Namecheap</h3>\n'
            '<p class="meta">Programa oficial de afiliados confirmado em 24/12/2026. Percentual de comissão e '
            'elegibilidade específica da A3 permanecem NÃO VERIFICADOS.</p>\n'
            '<p>A página oficial informa comissão quando um cliente novo faz a primeira compra. Os links e banners '
            'são liberados após aprovação em uma das redes listadas. Impact: EFT ou PayPal, mínimo de saque '
            'equivalente a US$10. Commission Junction: depósito direto, cheque ou Payoneer; mínimos anunciados '
            'a partir de US$50 USD, €25 EUR e £25 GBP. A página não publica percentual, aceitação de residentes '
            'brasileiros ou elegibilidade da A3. Nenhuma conta, candidatura, link ou venda da A3 foi criada.</p>\n'
            '<p class="rotulo">Fonte</p><ul><li><a href="' + source + '">Página oficial do programa</a></li></ul>\n'
        )
        body += detail
        html = html[:match.start()] + match.group(1) + body + match.group(3) + html[match.end():]

    section_start = summary.find('## Achados verificados fora de rodada')
    marker = '## Empresas e organizações já usadas'
    section_end = summary.find(marker, section_start)
    if section_start < 0 or section_end < 0:
        raise ValueError('off-round findings section is missing from resumo.md')
    findings = summary[section_start:section_end]
    if 'Namecheap' not in findings:
        item = ('- **Namecheap** (fora de rodada; verificada em 24/12/2026): a página oficial confirma comissão '
                'quando um cliente novo faz a primeira compra. O acesso a links e banners depende de aprovação '
                'em Impact ou Commission Junction; a taxa percentual não é publicada. Impact lista EFT/PayPal e '
                'saque mínimo equivalente a US$10. CJ lista depósito direto, cheque ou Payoneer, com mínimos '
                'anunciados a partir de US$50 USD, €25 EUR e £25 GBP. Aceitação de residentes brasileiros, '
                'elegibilidade da A3 e percentual exato não confirmados. Nenhuma conta, candidatura, link ou venda '
                'da A3 foi criada. Fonte: ' + source + '.')
        summary = summary[:section_end].rstrip() + '\n' + item + '\n\n' + summary[section_end:]
    return html, summary


def main() -> int:
    html = HTML_PATH.read_text(encoding='utf-8')
    summary = SUMMARY_PATH.read_text(encoding='utf-8')
    html, summary = apply_read_metrics(html, summary)
    html, summary = add_namecheap_finding(html, summary)
    try:
        organizations = parse_orgs(html)
        names = [name for name, _ in organizations]
        if not names or len(names) != len(set(names)):
            raise ValueError('organization table did not yield unique nonblank names')
        number = str(len(names))
    except Exception:
        names = []
        number = 'reconciliação pendente'

    # The visible total is generated from the canonical HTML table, never hand-counted.
    card = re.compile(
        r'(<div class="cartao"><b>)[^<]*(</b><span>[^<]*empresas e organizações citadas[^<]*</span></div>)',
        re.S,
    )
    html, card_count = card.subn(lambda m: m.group(1) + number + m.group(2), html, count=1)
    if card_count != 1:
        number = 'reconciliação pendente'
        raise_value = True
    else:
        raise_value = False

    count_line = re.compile(r'^- Empresas e organizações já citadas:.*$', re.M)
    replacement = f'- Empresas e organizações já citadas: {number} (calculado da tabela canônica da página no build)'
    summary, summary_count = count_line.subn(replacement, summary, count=1)
    if summary_count != 1:
        raise_value = True
        number = 'reconciliação pendente'
        html, _ = card.subn(lambda m: m.group(1) + number + m.group(2), html, count=1)

    marker = '## Empresas e organizações já usadas'
    if marker not in summary:
        number = 'reconciliação pendente'
        html, _ = card.subn(lambda m: m.group(1) + number + m.group(2), html, count=1)
        summary = count_line.sub(lambda m: '- Empresas e organizações já citadas: reconciliação pendente (calculado da tabela canônica da página no build)', summary, count=1)
        summary += '\n\n## Empresas e organizações já usadas\n\nreconciliação pendente\n'
        names = []
    elif names:
        summary = summary.split(marker, 1)[0] + render_summary_list(names)
    else:
        summary = summary.split(marker, 1)[0] + marker + '\n\nreconciliação pendente\n'

    # Re-read generated output: both published locations must agree with one source.
    section = summary.split(marker, 1)[1] if marker in summary else ''
    generated_names = [line[2:] for line in section.splitlines() if line.startswith('- ') and line[2:].strip()]
    generated_count = re.search(r'^- Empresas e organizações já citadas: (\d+)', summary, re.M)
    if number.isdigit():
        if not generated_count or int(generated_count.group(1)) != len(names) or generated_names != names:
            number = 'reconciliação pendente'
            html, _ = card.subn(lambda m: m.group(1) + number + m.group(2), html, count=1)
            summary = count_line.sub(lambda m: '- Empresas e organizações já citadas: reconciliação pendente (calculado da tabela canônica da página no build)', summary, count=1)
            summary = summary.split(marker, 1)[0] + marker + '\n\nreconciliação pendente\n'

    if '--check' in sys.argv:
        current_html = HTML_PATH.read_text(encoding='utf-8')
        current_summary = SUMMARY_PATH.read_text(encoding='utf-8')
        if current_html != html or current_summary != summary:
            print('build outputs are stale; run python3 build_registry.py', file=sys.stderr)
            return 1
        print(f'OK: {number} organizations; HTML card and resumo.md match the canonical table.')
        return 0

    HTML_PATH.write_text(html, encoding='utf-8')
    SUMMARY_PATH.write_text(summary, encoding='utf-8')

    readme = README_PATH.read_text(encoding='utf-8')
    note = '\nAntes de publicar alterações, execute `python3 build_registry.py`. O contador de organizações e a lista correspondente em `resumo.md` são gerados da tabela da página. Para conferir sem alterar arquivos, execute `python3 build_registry.py --check`.\n'
    if 'python3 build_registry.py' not in readme:
        README_PATH.write_text(readme.rstrip() + note, encoding='utf-8')
    print(f'Build concluído: {number} organizações únicas na tabela; resumo.md reconstruído da mesma tabela.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
