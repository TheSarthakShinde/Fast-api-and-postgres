from dotenv import load_dotenv
import os
from sqlalchemy import text,create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column,sessionmaker
from sqlalchemy import Column, String, Integer


#step 1 
#get url from env file
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
# print(DATABASE_URL)

#step 2 
#creating engine 

engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    version = conn.execute(text("SELECT version()")).scalar()
    print("PostgreSQL Version:", version.split(",")[0])

# '''

# declarative = delclare / describr what a table looks like
# base = its parent class everything rlse built on top of this
# '''

# class Base(DeclarativeBase):
#     pass 

# class StudentDB(Base):
#     __tablename__ = "student_records"
#     id = Column(String,primary_key = True)
#     name = Column(String(50),nullable =  False)
#     age = Column(Integer,nullable= False)
#     course = Column(String(50),nullable=False)
#     marks = Column(Integer,nullable=False)
#     email = Column(String,unique=True,nullable=False)

# Base.metadata.create_all(bind=engine)
# print("table ready")

# SessionLocal = sessionmaker(bind=engine)
# db = SessionLocal()

# if db.get(StudentDB,"S002") is None:
#     db.add(StudentDB(id="S002",
#                      name="samir chougule",
#                      age = 40,
#                      course="MHJ",
#                      marks=99,
#                      email="samya@gmail.com"))
#     db.commit()

# ####read data
# # for i in db.query(StudentDB).all():
# #     print(i.id,i.name,i.age, i.marks,i.course, i.email)


# #update 

# sarth = db.get(StudentDB,"S001")
# # sarth.marks = 90 
# sarth.course = "aiml"
# db.commit()








