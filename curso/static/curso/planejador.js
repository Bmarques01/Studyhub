// Planejador: arrastar uma disciplina para outro semestre a fixa ali; clicar abre a janela.
// Depois de salvar, a página recarrega: o plano inteiro é recalculado no Django.

const pagina = document.querySelector('.planejador');
const dialogo = document.getElementById('dialogo-planejada');
const form = document.getElementById('form-planejada');
const TEXTO_DA_REGRA = { sempre: 'todo semestre', 1: 'só no /1', 2: 'só no /2' };
let arrastada = null;

async function fixar(cartao, letivo) {
    const dados = new FormData();
    dados.append('semestre_planejado', letivo);
    try {
        const resposta = await fetch(cartao.dataset.url, {
            method: 'POST',
            headers: { 'X-CSRFToken': pagina.dataset.csrf, 'X-Requested-With': 'fetch' },
            body: dados,
        });
        if (!resposta.ok) throw new Error(resposta.status);
    } catch (erro) {
        alert('Não consegui salvar a mudança.');
    }
    location.hash = 'p' + cartao.id.slice(1);
    location.reload();
}

document.querySelectorAll('.planejada[draggable]').forEach(cartao => {
    cartao.addEventListener('dragstart', evento => {
        arrastada = cartao;
        cartao.classList.add('arrastando');
        evento.dataTransfer.effectAllowed = 'move';
    });
    cartao.addEventListener('dragend', () => {
        cartao.classList.remove('arrastando');
        document.querySelectorAll('.recebendo').forEach(c => c.classList.remove('recebendo'));
        arrastada = null;
    });
    cartao.addEventListener('click', () => abrir(cartao));
});

document.querySelectorAll('.plano-coluna').forEach(coluna => {
    coluna.addEventListener('dragover', evento => {
        if (!arrastada) return;
        evento.preventDefault();  // sem isso o navegador não deixa soltar aqui
        coluna.classList.add('recebendo');
    });
    coluna.addEventListener('dragleave', evento => {
        if (!coluna.contains(evento.relatedTarget)) coluna.classList.remove('recebendo');
    });
    coluna.addEventListener('drop', evento => {
        evento.preventDefault();
        coluna.classList.remove('recebendo');
        if (!arrastada || arrastada.closest('.plano-coluna') === coluna) return;  // mesmo lugar: nada muda
        coluna.querySelector('.plano-lista').appendChild(arrastada);
        fixar(arrastada, coluna.dataset.letivo);
    });
});

function abrir(cartao) {
    const d = cartao.dataset;
    form.action = d.url;
    // textContent: os textos entram como texto puro, nunca como código
    document.getElementById('dlg-codigo').textContent = `${d.codigo} · ${d.horas}h`;
    document.getElementById('dlg-nome').textContent = d.nome;
    document.getElementById('dlg-regra').textContent =
        `Oferta usada no plano: ${TEXTO_DA_REGRA[d.regra]}.`;
    document.getElementById('dlg-requisitos').textContent =
        d.requisitos ? `Pré-requisitos: ${d.requisitos}` : 'Sem pré-requisitos.';
    // optativa/transversal: "automático" quer dizer tirar do plano (ela volta a ser uma vaga)
    form.elements.semestre_planejado.options[0].textContent =
        d.bloco === 'obrigatoria' ? 'automático' : 'tirar do plano (volta a ser vaga)';
    form.elements.semestre_planejado.value = d.semestre;
    if (form.elements.semestre_planejado.value !== d.semestre) {
        form.elements.semestre_planejado.value = '';  // fixada num semestre que já passou
    }
    form.elements.oferta.value = d.oferta;
    dialogo.showModal();
}

dialogo.querySelector('[data-fechar]').addEventListener('click', () => dialogo.close());
dialogo.addEventListener('click', evento => {
    if (evento.target === dialogo) dialogo.close();  // clicar fora fecha
});

// Depois de salvar, destaca a disciplina que mudou
if (location.hash.startsWith('#p')) {
    document.querySelector(location.hash)?.scrollIntoView({ block: 'center', inline: 'center' });
}
