# EXPENDUR - organization_service.py
# Manages employees, departments and categories.

import re
from flask import Blueprint, jsonify, request, session, current_app
from firebase_admin import auth, firestore
from google.api_core.exceptions import AlreadyExists
from firebase_config import db, firebase_app
from security import require_roles

organization_bp = Blueprint('organization', __name__, url_prefix='/api/admin')
ROLES = {'employee','manager','finance','auditor'}

def fail(message, code=400):
    return jsonify(success=False, message=message), code

def payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError('Invalid request data.')
    return data

def text(data, key, maximum=100, required=True):
    value = data.get(key, '')
    if not isinstance(value, str):
        raise ValueError('Invalid '+key)
    value = value.strip()
    if len(value)>maximum or (required and not value):
        raise ValueError('Invalid '+key)
    return value

def audit(batch, action, module, target):
    batch.set(db.collection('audit_logs').document(), dict(action=action,module=module,target_id=target,performed_by=session['uid'],performed_by_role=session['role'],created_at=firestore.SERVER_TIMESTAMP))

def records(collection):
    result = []
    for document in db.collection(collection).stream():
        record = document.to_dict()
        record['id'] = document.id
        result.append(record)
    return result

def safe_error():
    current_app.logger.exception('Organization operation failed')
    return fail('Operation failed. Check server logs before retrying.',503)

@organization_bp.route('/departments', methods=['GET','POST'])
@require_roles('super_admin')
def departments():
    try:
        if request.method=='GET':
            users=records('users')
            rows=records('departments')
            for r in rows:
                r['employee_count']=sum(u.get('department_id')==r['id'] and u.get('active') is True for u in users)
            return jsonify(success=True,departments=rows,total=len(rows))
        d=payload()
        code=text(d,'code',15).upper()
        name=text(d,'name')
        description=text(d,'description',500,False)
        if not re.fullmatch(r'[A-Z0-9_-]{2,15}',code):
            raise ValueError('Invalid department code.')
        batch=db.batch()
        batch.create(db.collection('departments').document(code),dict(code=code,name=name,description=description,active=True,created_by=session['uid'],created_at=firestore.SERVER_TIMESTAMP,updated_at=firestore.SERVER_TIMESTAMP))
        audit(batch,'DEPARTMENT_CREATED','departments',code)
        batch.commit()
        return jsonify(success=True,id=code),201
    except ValueError as e:
        return fail(str(e))
    except AlreadyExists:
        return fail('Department code already exists.',409)
    except Exception:
        return safe_error()

@organization_bp.route('/departments/<department_id>',methods=['PUT'])
@organization_bp.route('/departments/<department_id>/status',methods=['PATCH'])
@require_roles('super_admin')
def department_update(department_id):
    try:
        ref=db.collection('departments').document(department_id)
        if not ref.get().exists:
            return fail('Department not found.',404)
        d=payload()
        if request.method=='PATCH':
            if type(d.get('active')) is not bool:
                raise ValueError('Invalid status.')
            changes={'active':d['active']}
        else:
            changes={'name':text(d,'name'),'description':text(d,'description',500,False)}
        batch=db.batch()
        batch.update(ref,dict(changes,updated_at=firestore.SERVER_TIMESTAMP))
        audit(batch,'DEPARTMENT_UPDATED','departments',department_id)
        batch.commit()
        return jsonify(success=True)
    except ValueError as e:
        return fail(str(e))
    except Exception:
        return safe_error()

def employee_fields(d):
    role=text(d,'role')
    dept=text(d,'department_id',15)
    if role not in ROLES:
        raise ValueError('Invalid role.')
    snap=db.collection('departments').document(dept).get()
    if not snap.exists or snap.to_dict().get('active') is not True:
        raise ValueError('Select an active department.')
    manager=text(d,'manager_id',128,False)
    if manager:
        m=db.collection('users').document(manager).get()
        if not m.exists or m.to_dict().get('role')!='manager' or m.to_dict().get('active') is not True or m.to_dict().get('department_id')!=dept:
            raise ValueError('Select an active manager in the same department.')
        if role!='employee':
            raise ValueError('Only employees may be assigned a reporting manager.')
    return dict(name=text(d,'name'),role=role,department_id=dept,department=snap.to_dict()['name'],manager_id=manager)

@organization_bp.route('/employees',methods=['GET','POST'])
@require_roles('super_admin')
def employees():
    try:
        if request.method=='GET':
            keys=['name','email','role','department','department_id','employee_id','active','manager_id']
            return jsonify(success=True,employees=[dict(id=u['id'],**{k:u.get(k) for k in keys}) for u in records('users')])
        d=payload()
        fields=employee_fields(d)
        email=text(d,'email',254).lower()
        eid=text(d,'employee_id',40).upper()
        password=d.get('password')
        if not re.fullmatch(r'[A-Z0-9_-]{2,40}',eid):
            raise ValueError('Invalid employee ID.')
        if not isinstance(password,str) or not 12<=len(password)<=128:
            raise ValueError('Password must contain 12–128 characters.')
        if any(u.get('employee_id')==eid for u in records('users')):
            return fail('Employee ID already exists.',409)
        account=auth.create_user(email=email,password=password,display_name=fields['name'],app=firebase_app)
        try:
            batch=db.batch()
            batch.create(db.collection('employee_ids').document(eid),{'uid':account.uid})
            batch.create(db.collection('users').document(account.uid),dict(fields,email=email,employee_id=eid,active=True,created_at=firestore.SERVER_TIMESTAMP))
            audit(batch,'EMPLOYEE_CREATED','users',account.uid)
            batch.commit()
        except Exception:
            # Check whether the commit succeeded before compensating.
            if not db.collection('users').document(account.uid).get().exists:
                auth.delete_user(account.uid,app=firebase_app)
            raise
        return jsonify(success=True,id=account.uid),201
    except (ValueError,auth.EmailAlreadyExistsError,AlreadyExists) as e:
        return fail('Email or employee ID already exists.' if not isinstance(e,ValueError) else str(e),409 if not isinstance(e,ValueError) else 400)
    except Exception:
        return safe_error()

@organization_bp.route('/employees/<uid>',methods=['PUT'])
@organization_bp.route('/employees/<uid>/status',methods=['PATCH'])
@require_roles('super_admin')
def employee_update(uid):
    try:
        ref=db.collection('users').document(uid)
        snap=ref.get()
        if not snap.exists:
            return fail('Employee not found.',404)
        old=snap.to_dict()
        if old.get('role')=='super_admin':
            return fail('Super Admin cannot be modified here.',403)
        d=payload()
        if request.method=='PATCH':
            if type(d.get('active')) is not bool:
                raise ValueError('Invalid status.')
            changes={'active':d['active']}
            # Firestore is the application access authority; update it first.
        else:
            changes=employee_fields(d)
            if changes['manager_id']==uid:
                raise ValueError('Cannot report to yourself.')
        batch=db.batch()
        batch.update(ref,dict(changes,updated_at=firestore.SERVER_TIMESTAMP))
        audit(batch,'EMPLOYEE_UPDATED','users',uid)
        batch.commit()
        if 'active' in changes:
            auth.update_user(uid,disabled=not changes['active'],app=firebase_app)
            if not changes['active']:
                auth.revoke_refresh_tokens(uid,app=firebase_app)
        return jsonify(success=True)
    except ValueError as e:
        return fail(str(e))
    except Exception:
        return safe_error()

@organization_bp.route('/audit-logs')
@require_roles('super_admin')
def logs():
    try:
        return jsonify(success=True,logs=[dict(d.to_dict(),id=d.id) for d in db.collection('audit_logs').order_by('created_at',direction=firestore.Query.DESCENDING).limit(100).stream()])
    except Exception:
        return safe_error()

@organization_bp.route('/categories',methods=['GET','POST'])
@require_roles('super_admin')
def categories():
    try:
        if request.method=='GET':
            return jsonify(success=True,categories=records('categories'))
        d=payload()
        code=text(d,'code',15).upper()
        if not re.fullmatch(r'[A-Z0-9_-]{2,15}',code):
            raise ValueError('Invalid category code.')
        batch=db.batch()
        batch.create(db.collection('categories').document(code),dict(code=code,name=text(d,'name'),description=text(d,'description',500,False),active=True,created_at=firestore.SERVER_TIMESTAMP))
        audit(batch,'CATEGORY_CREATED','categories',code)
        batch.commit()
        return jsonify(success=True),201
    except AlreadyExists:
        return fail('Category code already exists.',409)
    except ValueError as e:
        return fail(str(e))
    except Exception:
        return safe_error()

@organization_bp.route('/categories/<code>',methods=['PUT','PATCH'])
@require_roles('super_admin')
def category_update(code):
    try:
        ref=db.collection('categories').document(code)
        if not ref.get().exists:
            return fail('Category not found.',404)
        d=payload()
        if request.method=='PATCH':
            if type(d.get('active')) is not bool:
                raise ValueError('Invalid status.')
            changes={'active':d['active']}
        else:
            changes=dict(name=text(d,'name'),description=text(d,'description',500,False))
        batch=db.batch()
        batch.update(ref,dict(changes,updated_at=firestore.SERVER_TIMESTAMP))
        audit(batch,'CATEGORY_UPDATED','categories',code)
        batch.commit()
        return jsonify(success=True)
    except ValueError as e:
        return fail(str(e))
    except Exception:
        return safe_error()

@organization_bp.route('/employees/<uid>/recovery',methods=['POST'])
@require_roles('super_admin')
def recovery(uid):
    try:
        snap=db.collection('users').document(uid).get()
        if not snap.exists:
            return fail('Account not found.',404)
        user=snap.to_dict()
        if user.get('role')=='super_admin' or user.get('active') is not True:
            return fail('Recovery not allowed for this account.',403)
        account=auth.get_user(uid,app=firebase_app)
        if account.disabled:
            return fail('Account disabled.',403)
        link=auth.generate_password_reset_link(account.email,app=firebase_app)
        batch=db.batch()
        audit(batch,'PASSWORD_RECOVERY_LINK_CREATED','users',uid)
        batch.commit()
        return jsonify(success=True,link=link)
    except Exception:
        return safe_error()

@organization_bp.route('/profile')
@require_roles('super_admin')
def profile():
    u=db.collection('users').document(session['uid']).get().to_dict()
    return jsonify(success=True,profile={k:u.get(k) for k in ('name','email','role','employee_id','department')})
