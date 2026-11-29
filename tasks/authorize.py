from fastapi import APIRouter,Query,Body,Depends,HTTPException,Cookie
from fastapi.responses import * #type:ignore
from database import get_db,AsyncSession
from sqlalchemy import select
from models import*
import bcrypt
from auth import*
from datetime import datetime,timedelta

authrouter=APIRouter()

@authrouter.get('/')
async def log_in():
    return FileResponse('templates/login.html')

@authrouter.get('/register')
async def reg_in():
    return FileResponse('templates/register.html')

@authrouter.post('/reg')
async def register(data=Body(),db:AsyncSession=Depends(get_db)):
    result=(await db.execute(select(User).filter(User.name==data['name']))).first()
    if result:
        raise HTTPException(400, 'Пользователь с таким логин уже есть!')
    if len(data['password'])<8 or len(data['name'])<4:
        raise HTTPException(400, 'Минимальное кол-во символов в пароле 8, а в логине 4')
    target=User(name=data['name'], password=bcrypt.hashpw(data['password'].encode(), bcrypt.gensalt()).decode(), role=data['role'])
    db.add(target)
    await db.commit()
    return {'status':'ok', 'redirect_url':'/'}

@authrouter.post('/login')
async def login(data=Body(), db:AsyncSession=Depends(get_db)):
    result=(await db.execute(select(User).filter(User.name==data['name']))).first()
    if not result:
        raise HTTPException(400, 'Такого пользователя еще нет!')
    user=result[0]
    if not(bcrypt.checkpw(data['password'].encode(), user.password.encode())):
        raise HTTPException(400, 'Неправильный логин или пароль')
    token=create_token(user.name, timedelta=timedelta(hours=1))
    refresh=create_token(user.name, timedelta=timedelta(days=30))
    if user.last_seen:
        user.last_seen = datetime.now() 
    user.refresh_token=refresh
    await db.commit()
    return {'status':'ok','redirect_url':f'/mainpageRED?token={token}&refresh={refresh}'}

@authrouter.get('/mainpageRED')
async def mainpageRED(token=Query(), refresh=Query(), db:AsyncSession=Depends(get_db)):
    name=get_by_token(token)
    result=(await db.execute(select(User).filter(User.name==name))).first()
    if not result:
        raise HTTPException(400, 'Такого пользователя еще нет!')
    user=result[0]
    response=RedirectResponse('/mainpage')
    response.set_cookie(key='token',value=token, max_age=3600, path='/', httponly=True, samesite='lax',secure=True)
    response.set_cookie(key='refresh_token',value=refresh, max_age=3600*24*30, path='/', httponly=True, samesite='lax',secure=True)
    return response

@authrouter.post('/refresh')
async def refresh(refresh_token=Cookie(), db:AsyncSession=Depends(get_db)):
    name=get_by_token(refresh_token)
    result=(await db.execute(select(User).filter(User.name==name))).first()
    if not result:
        raise HTTPException(400, 'Такого пользователя еще нет!')
    user=result[0]
    if user.refresh_token!=refresh_token: raise HTTPException(401,'Неверный токен')
    response=JSONResponse({'status':'ok'})
    response.set_cookie('token', create_token(user.name, timedelta=timedelta(hours=1)), max_age=3600, path='/', httponly=True, samesite='lax',secure=True)
    return response