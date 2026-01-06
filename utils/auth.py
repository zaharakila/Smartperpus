from flask import session

def login_admin(user):
    session['admin_id'] = user['id']
    session['admin_username'] = user['username']

def logout_admin():
    session.pop('admin_id', None)
    session.pop('admin_username', None)

def is_admin_logged_in():
    return 'admin_id' in session

def login_member(user):
    session['member_id'] = user['id']
    session['member_name'] = user['name']

def logout_member():
    session.pop('member_id', None)
    session.pop('member_name', None)

def is_member_logged_in():
    return 'member_id' in session
