from flask import request
from flask_login import current_user, login_required

from app.extensions import db
from app.models.task import Task
from app.responses import erro as _erro, ok as _ok
from app.tasks import tasks
from app.tasks.forms import TaskForm, TaskUpdateForm, StatusForm


CAMPOS_EDITAVEIS = ("title", "description", "priority", "due_date", "category")


@tasks.before_request
def exigir_json():
    if request.method in ["POST", "PATCH"] and not request.is_json:
        return _erro("Envie os dados como JSON.", 415)


def _task_json(task):
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "priority": task.priority,
        "status": task.status,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "category": task.category,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def _buscar_task_por_id(task_id):
    # Tarefa inexistente ou de outro usuário -> 404 (não revela que o id existe).
    return db.first_or_404(db.select(Task).filter_by(id=task_id, user_id=current_user.id))


@tasks.get("/<int:task_id>")
@login_required
def detalhar_task(task_id):
    return _ok(task=_task_json(_buscar_task_por_id(task_id)))


@tasks.patch("/<int:task_id>")
@login_required
def atualizar_task(task_id):
    task = _buscar_task_por_id(task_id)
    form = TaskUpdateForm()
    if not form.validate_on_submit():
        return _erro("Dados inválidos.", 400, form.errors)
    
    dados = request.get_json()
        
    if "title" in dados and not form.title.data:
        return _erro("O título não pode ser vazio.", 400, {"title": ["O título não pode ser vazio."]})
    
    for campo in CAMPOS_EDITAVEIS:
        if campo in dados:
            setattr(task, campo, getattr(form, campo).data)
    

    db.session.commit()
    return _ok(task=_task_json(task))

@tasks.patch("/<int:task_id>/status")
@login_required
def atualizar_status(task_id):
    task = _buscar_task_por_id(task_id)
    form = StatusForm()
    if not form.validate_on_submit():
        return _erro("Dados inválidos.", 400, form.errors)

    task.status = form.status.data
    db.session.commit()
    return _ok(task=_task_json(task))


@tasks.delete("/<int:task_id>")
@login_required
def deletar_task(task_id):
    task = _buscar_task_por_id(task_id)
    db.session.delete(task)
    db.session.commit()
    return "", 204


@tasks.get("")
@login_required
def listar_tasks():
    consulta = (
        db.select(Task)
        .filter_by(user_id=current_user.id)
        .order_by(Task.created_at.desc(), Task.id.desc())
    )
    tarefas = db.session.scalars(consulta).all()
    return _ok(tasks=[_task_json(task) for task in tarefas])





@tasks.post("")  # com o url_prefix, vira POST /tasks
@login_required
def create_task():
    form = TaskForm()
    if not form.validate_on_submit():
        return _erro("Dados inválidos.", 400, form.errors)

    task = Task(
        title=form.title.data,
        description=form.description.data,
        priority=form.priority.data or "media",
        due_date=form.due_date.data,
        category=form.category.data,
        user_id=current_user.id,
    )
    db.session.add(task)
    db.session.commit()

    return _ok(201, task=_task_json(task))


