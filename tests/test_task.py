import pytest

from app.models import User
from app.models.task import Task
from tests.test_auth import USUARIO, entrar

URL_TASKS = "/tasks"  # POST cria, GET lista


@pytest.fixture
def cliente_logado(client, usuario):
    entrar(client)
    return client


def criar(client, **dados):
    return client.post(URL_TASKS, json={"title": "Estudar Flask", **dados})


def listar(client):
    return client.get(URL_TASKS)

def editar(client, task_id, **dados):
    return client.patch(f"{URL_TASKS}/{task_id}", json=dados)

def titulos(resposta):
    return [task["title"] for task in resposta.get_json()["tasks"]]

def mudar_status(client, task_id, status):
    return client.patch(f"{URL_TASKS}/{task_id}/status", json={"status": status})


def criar_tarefa_da_bia(db):
    bia = User(name="Bia", email="bia@exemplo.com")
    bia.set_password("senha1234")
    db.session.add(bia)
    db.session.flush()  # gera o bia.id

    task = Task(title="Tarefa da Bia", user_id=bia.id)
    db.session.add(task)
    db.session.commit()
    return task.id


def test_criar_tarefa_logado(cliente_logado, db):
    resposta = criar(cliente_logado)
    assert resposta.status_code == 201
    assert resposta.get_json()["task"]["status"] == "pendente"

    task = db.session.scalar(db.select(Task))
    ana = db.session.scalar(db.select(User).filter_by(email=USUARIO["email"]))
    assert task.user_id == ana.id


@pytest.mark.parametrize("titulo", ["", "   "])
def test_titulo_vazio_retorna_400(cliente_logado, titulo):
    resposta = criar(cliente_logado, title=titulo)
    assert resposta.status_code == 400 and "title" in resposta.get_json()["errors"]


def test_criar_sem_login_retorna_401(client):
    assert criar(client).status_code == 401


def test_data_em_formato_errado_retorna_400(cliente_logado):
    resposta = criar(cliente_logado, due_date="31/12/2026")
    assert resposta.status_code == 400 and "due_date" in resposta.get_json()["errors"]


def test_listar_sem_tarefas_retorna_lista_vazia(cliente_logado):
    resposta = listar(cliente_logado)
    assert resposta.status_code == 200
    assert resposta.get_json()["tasks"] == []


def test_listar_mostra_so_as_tarefas_do_usuario(cliente_logado, db):
    # Bia e a tarefa dela entram direto pelo banco, sem passar pela API.
    bia = User(name="Bia", email="bia@exemplo.com")
    bia.set_password("senha1234")
    db.session.add(bia)
    db.session.flush()  # gera o bia.id
    db.session.add(Task(title="Tarefa da Bia", user_id=bia.id))
    db.session.commit()

    criar(cliente_logado, title="Tarefa da Ana")

    resposta = listar(cliente_logado)
    assert resposta.status_code == 200
    assert titulos(resposta) == ["Tarefa da Ana"]
    assert "Tarefa da Bia" not in titulos(resposta)


def test_listar_sem_login_retorna_401(client):
    assert listar(client).status_code == 401


def test_listar_mais_nova_primeiro(cliente_logado):
    criar(cliente_logado, title="Primeira")
    criar(cliente_logado, title="Segunda")
    assert titulos(listar(cliente_logado)) == ["Segunda", "Primeira"]


def test_editar_tarefa(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa antiga")
    task_id = resposta.get_json()["task"]["id"]

    resposta = editar(cliente_logado, task_id, title="Tarefa nova", priority="alta")
    assert resposta.status_code == 200
    assert resposta.get_json()["task"]["title"] == "Tarefa nova"
    assert resposta.get_json()["task"]["priority"] == "alta"


def test_editar_sem_login_retorna_401(client):
    assert editar(client, 1, title="Tarefa nova").status_code == 401

def test_editar_tarefa_inexistente_retorna_404(cliente_logado):
    resposta = editar(cliente_logado, 999, title="Tarefa nova")
    assert resposta.status_code == 404

def test_editar_so_titulo_mantem_outros_campos(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa antiga", priority="baixa", category="Estudos")
    task_id = resposta.get_json()["task"]["id"]

    resposta = editar(cliente_logado, task_id, title="Tarefa nova")
    assert resposta.status_code == 200
    assert resposta.get_json()["task"]["title"] == "Tarefa nova"
    assert resposta.get_json()["task"]["priority"] == "baixa"
    assert resposta.get_json()["task"]["category"] == "Estudos"

@pytest.mark.parametrize("titulo", ["", "   "])
def test_editar_titulo_vazio_retorna_400(cliente_logado, titulo):
    resposta = criar(cliente_logado, title="Tarefa antiga")
    task_id = resposta.get_json()["task"]["id"]

    resposta = editar(cliente_logado, task_id, title=titulo)
    assert resposta.status_code == 400
    assert "title" in resposta.get_json()["errors"]

def test_editar_so_prioridade_sem_titulo(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa antiga", priority="baixa")
    task_id = resposta.get_json()["task"]["id"]

    resposta = editar(cliente_logado, task_id, priority="alta")
    assert resposta.status_code == 200
    assert resposta.get_json()["task"]["title"] == "Tarefa antiga"
    assert resposta.get_json()["task"]["priority"] == "alta"

def remover(client, task_id):
    return client.delete(f"{URL_TASKS}/{task_id}")


def test_deletar_task(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa a ser deletada")
    task_id = resposta.get_json()["task"]["id"]

    resposta = remover(cliente_logado, task_id)
    assert resposta.status_code == 204

    # Verifica que a tarefa não existe mais
    resposta = remover(cliente_logado, task_id)
    assert resposta.status_code == 404

def test_deletar_sem_login_retorna_401(client):
    assert remover(client, 1).status_code == 401

def test_deletar_task_inexistente_retorna_404(cliente_logado):
    resposta = remover(cliente_logado, 999)
    assert resposta.status_code == 404

def test_nao_ve_tarefa_de_outro_usuario(cliente_logado, db):
    task_id = criar_tarefa_da_bia(db)

    resposta = cliente_logado.get(f"{URL_TASKS}/{task_id}")
    assert resposta.status_code == 404


def test_nao_edita_tarefa_de_outro_usuario(cliente_logado, db):
    task_id = criar_tarefa_da_bia(db)

    resposta = editar(cliente_logado, task_id, title="Hackeada")
    assert resposta.status_code == 404

    task = db.session.get(Task, task_id)
    assert task.title == "Tarefa da Bia"


def test_nao_remove_tarefa_de_outro_usuario(cliente_logado, db):
    task_id = criar_tarefa_da_bia(db)

    resposta = remover(cliente_logado, task_id)
    assert resposta.status_code == 404

    assert db.session.get(Task, task_id) is not None

@pytest.mark.parametrize("status", ["pendente", "em_andamento", "concluido"])
def test_mudar_status(cliente_logado, status):
    resposta = criar(cliente_logado, title="Tarefa para mudar status")
    task_id = resposta.get_json()["task"]["id"]

    resposta = mudar_status(cliente_logado, task_id, status)
    assert resposta.status_code == 200
    assert resposta.get_json()["task"]["status"] == status

def test_mudar_status_invalido_retorna_400(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa para mudar status")
    task_id = resposta.get_json()["task"]["id"]

    resposta = mudar_status(cliente_logado, task_id, "invalido")
    assert resposta.status_code == 400
    assert "status" in resposta.get_json()["errors"]

def test_status_ausente_retorna_400(cliente_logado):
    resposta = criar(cliente_logado, title="Tarefa para mudar status")
    task_id = resposta.get_json()["task"]["id"]

    resposta = cliente_logado.patch(f"{URL_TASKS}/{task_id}/status", json={})
    assert resposta.status_code == 400
    assert "status" in resposta.get_json()["errors"]

def test_mudar_status_sem_login_retorna_401(client):
    assert mudar_status(client, 1, "pendente").status_code == 401

def test_mudar_status_inexistente_retorna_404(cliente_logado):
    resposta = mudar_status(cliente_logado, 999, "pendente")
    assert resposta.status_code == 404

def test_nao_muda_status_de_outro_usuario(cliente_logado, db):
    task_id = criar_tarefa_da_bia(db)

    resposta = mudar_status(cliente_logado, task_id, "concluido")
    assert resposta.status_code == 404

    task = db.session.get(Task, task_id)
    assert task.status == "pendente"
