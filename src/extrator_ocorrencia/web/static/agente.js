/* Agente operacional — conversa, renderização segura (textContent) e indicadores da sessão. */
(function () {
    'use strict';

    var log = document.getElementById('chat-log');
    if (!log) return;
    var form = document.getElementById('chat-form');
    var campo = document.getElementById('chat-texto');
    var botao = document.getElementById('chat-enviar');
    var contador = document.getElementById('chat-contador');
    var vazio = document.getElementById('chat-vazio');
    var ocupado = false;
    var sessao = { turnos: 0, bloqueios: 0, revisao: 0, custo: 0 };

    var ESTADOS = {
        RESPONDIDO: ['Respondido', 'st-ok'],
        REVISAO_NECESSARIA: ['Revisão necessária', 'st-revisao'],
        SEM_EVIDENCIA: ['Sem evidência', 'st-neutro'],
        RECUPERADO: ['Recuperação local', 'st-neutro'],
        FORA_DE_ESCOPO: ['Fora de escopo', 'st-neutro'],
        INDISPONIVEL: ['Indisponível', 'st-neutro'],
        BLOQUEADO: ['Bloqueado', 'st-bloqueio'],
        LIMITE_EXCEDIDO: ['Limite excedido', 'st-bloqueio'],
        ERRO_TECNICO: ['Erro técnico', 'st-erro']
    };
    var INTENCOES = {
        CONSULTAR_MANUAL: 'Consulta ao manual',
        ANALISAR_OCORRENCIA: 'Análise de ocorrência',
        RESUMIR_LOTE: 'Resumo do lote',
        CONVERSA: 'Conversa',
        FORA_DE_ESCOPO: 'Fora de escopo'
    };
    var CAMPOS = ['loja', 'tipo_ocorrencia', 'gravidade', 'acao_necessaria', 'responsavel_contato', 'regra_consultada'];

    function el(tag, classe, texto) {
        var n = document.createElement(tag);
        if (classe) n.className = classe;
        if (texto !== undefined && texto !== null) n.textContent = String(texto);
        return n;
    }

    function icone(nome) {
        var ns = 'http://www.w3.org/2000/svg';
        var svg = document.createElementNS(ns, 'svg');
        svg.setAttribute('class', 'icone');
        svg.setAttribute('aria-hidden', 'true');
        var use = document.createElementNS(ns, 'use');
        use.setAttribute('href', '#i-' + nome);
        svg.appendChild(use);
        return svg;
    }

    function detalhes(titulo, conteudo, aberto) {
        var d = el('details', 'turno-detalhe');
        if (aberto) d.open = true;
        d.appendChild(el('summary', null, titulo));
        d.appendChild(conteudo);
        return d;
    }

    function rolar() { log.scrollTop = log.scrollHeight; }

    function balaoUsuario(texto) {
        if (vazio) vazio.hidden = true;
        var b = el('div', 'balao balao-usuario');
        b.appendChild(el('span', 'sr-only', 'Você: '));
        b.appendChild(el('p', null, texto));
        log.appendChild(b);
        rolar();
    }

    function balaoSistema(texto) {
        var b = el('div', 'balao balao-sistema');
        b.appendChild(icone('alerta'));
        b.appendChild(el('span', null, texto));
        log.appendChild(b);
        rolar();
    }

    function tabelaOcorrencia(dados) {
        var dl = el('dl', 'campos campos-agente');
        CAMPOS.forEach(function (c) {
            if (dados[c] === undefined) return;
            var item = el('div', 'campo' + (c === 'acao_necessaria' || c === 'regra_consultada' ? ' campo-largo' : ''));
            item.appendChild(el('dt', null, c));
            item.appendChild(el('dd', null, dados[c]));
            dl.appendChild(item);
        });
        return dl;
    }

    function balaoAgente(t) {
        if (vazio) vazio.hidden = true;
        var b = el('article', 'balao balao-agente');
        var estado = ESTADOS[t.status] || [t.status, 'st-neutro'];
        var cab = el('div', 'balao-cab');
        cab.appendChild(el('span', 'selo ' + estado[1], estado[0]));
        if (t.intencao) cab.appendChild(el('span', 'etiqueta', INTENCOES[t.intencao] || t.intencao));
        if (t.ferramenta) {
            var f = el('span', 'etiqueta');
            f.appendChild(document.createTextNode('Ferramenta '));
            f.appendChild(el('b', null, t.ferramenta));
            cab.appendChild(f);
        }
        if (t.requer_revisao_humana) {
            var r = el('span', 'aviso-revisao');
            r.appendChild(icone('pessoa'));
            r.appendChild(document.createTextNode('Revisão humana'));
            cab.appendChild(r);
        }
        b.appendChild(cab);
        b.appendChild(el('p', 'balao-texto', t.resposta));

        if (t.ocorrencia) b.appendChild(tabelaOcorrencia(t.ocorrencia));

        if (t.citacoes && t.citacoes.length) {
            var lista = el('div', 'citacoes');
            lista.appendChild(el('p', 'rotulo-pequeno', 'Fontes citadas'));
            t.citacoes.forEach(function (c) {
                var q = el('blockquote', 'citacao-agente');
                q.appendChild(el('cite', null, c.trecho_id));
                q.appendChild(el('span', null, '“' + c.citacao + '”'));
                lista.appendChild(q);
            });
            b.appendChild(lista);
        }

        if (t.trechos && t.trechos.length) {
            var ul = el('ul', 'lista-trechos');
            t.trechos.forEach(function (x) {
                var li = el('li');
                li.appendChild(el('b', null, x.id));
                li.appendChild(document.createTextNode(' ' + x.titulo + ' · pontuação ' + x.pontuacao));
                ul.appendChild(li);
            });
            b.appendChild(detalhes('Trechos recuperados (' + t.trechos.length + ')', ul, false));
        }

        if (t.guardrails && t.guardrails.length) {
            var g = el('ul', 'lista-guard');
            t.guardrails.forEach(function (x) {
                var li = el('li');
                li.appendChild(el('code', null, x.codigo));
                li.appendChild(document.createTextNode(' ' + x.descricao));
                g.appendChild(li);
            });
            var bloqueio = t.status === 'BLOQUEADO' || t.status === 'LIMITE_EXCEDIDO';
            b.appendChild(detalhes('Guard rails acionados (' + t.guardrails.length + ')', g, bloqueio));
        }

        var m = t.metricas || {};
        var aud = el('dl', 'auditoria');
        [
            ['Roteamento', t.roteamento || '—'],
            ['Pergunta usada na busca', t.pergunta_autonoma || '—'],
            ['Chamadas à API', m.chamadas_api || 0],
            ['Tokens (entrada/saída)', (m.tokens_entrada || 0) + ' / ' + (m.tokens_saida || 0)],
            ['Custo estimado', 'US$ ' + (m.custo_usd_estimado || 0)],
            ['Latência', (t.latencia_ms || 0) + ' ms'],
            ['Alertas', (t.alertas && t.alertas.length) ? t.alertas.join(', ') : '—'],
            ['Turno', t.id + ' · ' + t.momento]
        ].forEach(function (par) {
            var d = el('div');
            d.appendChild(el('dt', null, par[0]));
            d.appendChild(el('dd', null, par[1]));
            aud.appendChild(d);
        });
        b.appendChild(detalhes('Auditoria do turno', aud, false));

        log.appendChild(b);
        rolar();
        contabilizar(t);
    }

    function contabilizar(t) {
        sessao.turnos += 1;
        if (t.status === 'BLOQUEADO' || t.status === 'LIMITE_EXCEDIDO') sessao.bloqueios += 1;
        if (t.requer_revisao_humana) sessao.revisao += 1;
        sessao.custo += (t.metricas && t.metricas.custo_usd_estimado) || 0;
        document.getElementById('kpi-turnos').textContent = sessao.turnos;
        document.getElementById('kpi-bloqueios').textContent = sessao.bloqueios;
        document.getElementById('kpi-revisao').textContent = sessao.revisao;
        document.getElementById('kpi-custo').textContent = 'US$ ' + sessao.custo.toFixed(5);
    }

    function digitando(ativo) {
        var atual = document.getElementById('chat-digitando');
        if (!ativo) { if (atual) atual.remove(); return; }
        var d = el('div', 'balao balao-agente digitando');
        d.id = 'chat-digitando';
        d.setAttribute('aria-label', 'O agente está processando');
        for (var i = 0; i < 3; i++) d.appendChild(el('span', 'ponto-digitando'));
        log.appendChild(d);
        rolar();
    }

    function enviar(texto) {
        texto = texto.trim();
        if (!texto || ocupado) return;
        ocupado = true;
        botao.disabled = true;
        balaoUsuario(texto);
        campo.value = '';
        contador.textContent = '0';
        digitando(true);
        fetch('/agente/mensagem', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({ texto: texto })
        }).then(function (r) {
            return r.json().catch(function () { return {}; }).then(function (dados) { return { ok: r.ok, dados: dados }; });
        }).then(function (res) {
            digitando(false);
            if (res.ok && res.dados && res.dados.status) balaoAgente(res.dados);
            else balaoSistema((res.dados && res.dados.erro) || 'Não foi possível processar a mensagem.');
        }).catch(function () {
            digitando(false);
            balaoSistema('Falha de conexão com o servidor local.');
        }).then(function () {
            ocupado = false;
            botao.disabled = false;
            campo.focus();
        });
    }

    form.addEventListener('submit', function (e) { e.preventDefault(); enviar(campo.value); });
    campo.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); enviar(campo.value); }
    });
    campo.addEventListener('input', function () { contador.textContent = campo.value.length; });

    document.querySelectorAll('[data-sugestao]').forEach(function (b) {
        b.addEventListener('click', function () { enviar(b.getAttribute('data-sugestao')); });
    });

    document.getElementById('agente-reiniciar').addEventListener('click', function () {
        if (ocupado) return;
        fetch('/agente/reiniciar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: '{}'
        }).then(function () { window.location.reload(); });
    });

    try {
        JSON.parse(document.getElementById('turnos-iniciais').textContent || '[]').forEach(function (t) {
            balaoUsuario(t.entrada || '');
            balaoAgente(t);
        });
    } catch (e) { /* histórico inválido: inicia vazio */ }
})();
