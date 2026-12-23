# part 1 load databse url from .env 
# ... all routes, including @app.get("/students") ...
import os
from dotenv import load_dotenv 


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# 3STEP 2 CREATE ENGINE (CONNECTION TO POSTGRES)
from  sqlalchemy import create_engine,text,Column, String, Integer

engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    version = conn.execute(text("SELECT version()")).scalar()
    print(f"connected to {version.split()[0]}")


# part 3 create sessionlocal and base 
from sqlalchemy.orm import DeclarativeBase, sessionmaker
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()


class Base(DeclarativeBase):
    pass 

# creae studentdb table 
class StudentDB(Base):
    __tablename__ = "student_records"
    id = Column(String,primary_key = True)
    name = Column(String(50),nullable =  False)
    age = Column(Integer,nullable= False)
    course = Column(String(50),nullable=False)
    marks = Column(Integer,nullable=False)
    email = Column(String,unique=True,nullable=False)

## bind engine -> every session travels to this road 
Base.metadata.create_all(bind=engine)
print("table ready ...")



#part 5 pydantic scehemas for input student create , student update
from pydantic import BaseModel, EmailStr,Field,field_validator,computed_field,ConfigDict
from fastapi import HTTPException
class StudentCreate(BaseModel):
    id : str  = Field(...,examples = ["S001"])
    name : str = Field(...,description = "enter valid name", min_length = 2, max_length = 50) 
    age : int  = Field(...,ge=1,le = 100)
    email : EmailStr 
    course : str = Field(...,max_length= 50)
    marks : int = Field(...,ge=0,le=100)

    @field_validator("name")
    @classmethod
    def checkname(cls,val):
        if not val.replace(" ","").isalpha():
            raise ValueError("name must be in alphabates")
        return val.title()

class StudentUpdate(BaseModel): #pydantic model
    
    name : str       |None = Field(None,description = "enter valid name", min_length = 2, max_length = 50) 
    age : int        |None = Field(None,ge=1,le = 100)
    email : EmailStr |None = None 
    course : str     |None = Field(None,max_length= 50)
    marks : int      |None = Field(None,ge=0,le=100)

    @field_validator("name")
    @classmethod
    def checkname(cls,val):
        if not val.replace(" ","").isalpha():
            raise ValueError("name must be in alphabates")
        return val.title()

##part 6 pydantic schemas for output (studentresponse, studentpage ,Message)
class StudentResponse(StudentCreate):
    # pydantic reads dictionary key,val into object which easy to access rather than {marks:89}
    model_config = ConfigDict(from_attribute=True)
    @computed_field
    @property
    def grade(self) -> str:
        if self.marks >= 90:return "A+"
        elif self.marks >= 80:return "A"
        elif self.marks >= 70 : return "B"
        elif self.marks >= 60 : return "C"
        else:return "F"



# part 7 get_db() -. 1 sesssion per request 
# opens a session,gives it to endpoint, always closes it , replaces load_data/save_data
#open session,pauses at yield while endpoint does its work and
# once endpoints completed it s works session will closes
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


#part 8 - create fast api app 
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI ,Path,Depends
from sqlalchemy.orm import Session

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers = ["*"]
)

# part 9 = get one studetn 
# Depends(get_db) = before runing this endpoint, run the get_db function 
# and return what it is returns
@app.get("/student/{student_id}",response_model=StudentResponse,tags=["GET ROUTES"])
def get_student(student_id : str = Path(...,description= "id of student"),
                db:Session = Depends(get_db)):# he database mdhun data ghenar mhnun db use kel
    student = db.get(StudentDB,student_id)#SELECT .. .from where studentid = 
    if student is None:
        raise HTTPException(status_code = 404,detail = f"student id{student_id} not found")
    return student 

# step 10 POST - create student 
from sqlalchemy.exc import IntegrityError
@app.post("/create",response_model = StudentResponse, status_code = 201)
def create_stu(student: StudentCreate,
               db: Session=Depends(get_db)):
    if db.get(StudentDB,student.id):
        raise HTTPException(status_code = 400, detail="student alrady exist")
    new_stu = StudentDB(**student.model_dump())
    db.add(new_stu)
    try:
        db.commit() 
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code = 400,detail=f"{student.email} is already used,try new")
    db.refresh(new_stu)
    return new_stu 


#part 11 - PUT - update 
@app.put("/updatestu/{stu_id}",tags=["PUT ROUTES"])
def updatestudent(student_update : StudentUpdate,
                  stu_id: str = Path(...,description="enter student id",examples=["S001"]),
                  db:Session = Depends(get_db)):
    
    student = db.get(StudentDB,stu_id) 

    if student is None:
        raise HTTPException(status_code = 404, detail = f"student with id {stu_id} not exist")
    changes = student_update.model_dump(exclude_unset = True)

    for key,val in changes.items():
        setattr(student,key,val)

    try:
        db.commit() 
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code = 400,detail=f"{student.email} is already used,try new")
    db.refresh(student)
    return student


#part 12 - delete 

@app.delete("/deletestu/{stu_id}")
def deletestu(stu_id:str = Path(...,description="eneter id"),
              db : Session = Depends(get_db)):
    student = db.get(StudentDB,stu_id)
    if student is None:
        raise HTTPException(status_code = 404, detail = f"student with id {stu_id} not exist")
    db.delete(student)
    db.commit()
    return {"msg":f"student with {stu_id} is deleted!.."}

from fastapi import Query
#part 13 - GET all student (filter + sort + pagiante)
from sqlalchemy import func
SORT_FIELDS = ["marks","age","name"]
ORDER_FIELDS = ["asc","dsc"]
@app.get("/students",tags=["GET ROUTES"])
def get_all(
    course: str = Query(None,description="enter course name"),
    sort_by : str = Query(None,description="enter sort by",examples=["marks,age,name"]),
    order_by : str = Query("asc",description="enter order",examples=["dsc"]),
    page : int = Query(1,ge= 1, description="enter page number"),
    limit : int = Query(1,ge= 1,le=100, description="enter number of records shown in page"),
    db: Session = Depends(get_db)):



    if sort_by is not None and sort_by not in SORT_FIELDS:
        raise HTTPException(status_code=400,detail=f"enter valid sort fieled from {SORT_FIELDS}")
    if order_by is not None and order_by not in ORDER_FIELDS:
        raise HTTPException(status_code=400,detail=f"enter valid order fieled from {ORDER_FIELDS}")
    
    query = db.query(StudentDB)# * from student_records

    if course:
        query = query.filter(func.lower(StudentDB.course)== course.lower())

    total_student = query.count()

    if sort_by:
        column = getattr(StudentDB, sort_by) # marks = studentDB.marks 
        if order_by == "desc":
            query = query.order_by(column.desc())
        else:
            query = query.order_by(column.asc())
    else:
        query = query.order_by(StudentDB.id)

    start = (page-1)* limit
    students = query.offset(start).limit(limit).all()
    return {
        "page":page,
        "limit":limit,
        "total student" : total_student,
        "students":students
    }

    
# ... all routes, including @app.get("/students") ...

from fastapi.staticfiles import StaticFiles
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="ui")
