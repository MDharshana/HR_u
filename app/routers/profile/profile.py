from fastapi import APIRouter, Depends,File, UploadFile, Form, Request,HTTPException
from sqlalchemy.orm import Session
from app.common.database_conn import get_db
from app.common.model import User
from app.common.model import ProfileTable
from app.schemas.profile import ProfileUpdate, ImageURL, GenderEnum
from fastapi import Request
from app.utils.security import get_current_user
from fastapi import FastAPI, File, UploadFile,Form
import shutil
from typing import Optional,Any, Dict
import uuid
import cloudinary
import cloudinary.uploader
from pathlib import Path
from datetime import datetime, date


router = APIRouter(prefix="/profiles", tags=["profiles"])

async def upload_to_cloudinary(file: UploadFile) ->  Dict[str, Any]:
    file_content = await file.read() 
    public_id = str(uuid.uuid4())
    result = cloudinary.uploader.upload(
        file_content,
        folder="profileImages_hr",
        public_id=public_id,   
        overwrite=True,     
        resource_type="image"
    )
    return {"uuid": result["public_id"],  
        "secure_url": result["secure_url"]}




        
# Update profile endpoint

def validate_dob(dob_value):
    if dob_value:
        # Parse string to date if needed
        if isinstance(dob_value, str):
            try:
                dob_value = datetime.strptime(dob_value, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("dateOfBirth must be in YYYY-MM-DD format")

        today = date.today()
        if dob_value > today:
            raise ValueError("Date of birth cannot be in the future")

        # Optional: check minimum age
        age = today.year - dob_value.year - ((today.month, today.day) < (dob_value.month, dob_value.day))
        if age < 18:
            raise ValueError("User must be at least 18 years old")
    return dob_value

@router.post("/create")
async def createProfile(name: str = Form(...), 
    gender: Optional[GenderEnum] = Form(None),
    dateOfBirth: Optional[date] = Form(None),
    designation: str = Form(...),
    companyName: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),      
    db: Session = Depends(get_db),
    user_data: User = Depends(get_current_user)
):  
    if gender == "":
       gender = None
    if dateOfBirth == "":
       dateOfBirth = None
    
    if companyName == "":
       companyName = None
    if dateOfBirth is not None:
       try:
           dateOfBirth_valid = validate_dob(dateOfBirth)
       except ValueError as e:
           raise HTTPException(status_code=422, detail=str("invalid dateOfBirth: " + str(e)))
    
    
    user = db.query(User).filter(User.id == user_data.id).first()
    if not user:
        return {"error": "User not found"}
    profile=db.query(ProfileTable).filter(ProfileTable.userId ==user_data.id).first()
    if profile:
        return {"error": "Profile already exists"}
    
    if file:
        profile_image_data = await upload_to_cloudinary(file)
        image_public_id = profile_image_data["uuid"]
        profile_image_path = profile_image_data["secure_url"]
        
   
    else:
        # Default image based on gender
        if gender is None:
            profile_image_path = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794159/default_wjormw.png"
        elif gender.lower() == "male":
            profile_image_path = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794267/male_fu4acn.jpg"
        elif gender.lower() == "female":
            profile_image_path = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794159/female_rwr0am.jpg"
        else:
            profile_image_path = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794159/default_wjormw.png"
        image_public_id = None
    profileImage= profile_image_path
   
    createProfile = ProfileTable(
        userId=user_data.id,
        name=name,
        gender=gender,
        profileImageUrl=profileImage,
        image_public_id=image_public_id,
        dateOfBirth=dateOfBirth,
        designation=designation,
        companyName=companyName,
        createdOn=user.createdOn
    )

    db.add(createProfile)
    db.commit()
    db.refresh(createProfile)

    return {"message": "Profile created successfully", "profile": createProfile}



@router.put("/update-profile/")
async def update_profile(
    name: Optional[str] = Form(None),
    gender: Optional[GenderEnum] = Form(None),
    dateOfBirth: Optional[date] = Form(None),
    designation: Optional[str] = Form(None),
    companyName: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    remove: Optional[bool] = False,
    db: Session = Depends(get_db),
    user_data: User = Depends(get_current_user)
):
    profile = db.query(ProfileTable).filter(
        ProfileTable.userId == user_data.id
    ).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    

    if file:
        profile_image_data = await upload_profile_image(file)
        profile.profileImage = profile_image_data["secure_url"]
        profile.image_public_id = profile_image_data["uuid"]

    elif remove:
        if profile.image_public_id:
            delete_profile_image(profile.image_public_id)
        else:
            return {"error": "No profile image to remove"}
        g = (gender or profile.gender or "other").lower()
        if g == "male":
            profile.profileImage = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794267/male_fu4acn.jpg"
        elif g == "female":
            profile.profileImage = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794159/female_rwr0am.jpg"
        else:
            profile.profileImage = "https://res.cloudinary.com/ds7itk6lz/image/upload/v1765794159/default_wjormw.png"

        profile.image_public_id = None

    
    if name not in (None, "", "string"):
        profile.name = name

    if gender is not None:
        profile.gender = gender

    if dateOfBirth is not None:
        profile.dateOfBirth = validate_dob(dateOfBirth)

    if designation not in (None, "", "string"):
        profile.designation = designation

    if companyName not in (None, "", "string"):
        profile.companyName = companyName

    db.commit()
    db.refresh(profile)

    return {
        "message": "Profile updated successfully",
        "profile": {
            "userId": profile.userId,
            "name": profile.name,
            "gender": profile.gender,
            "dateOfBirth": profile.dateOfBirth,
            "designation": profile.designation,
            "companyName": profile.companyName,
            "profileImage": profile.profileImageUrl,
            "createdOn": profile.createdOn,
            "updatedOn": profile.updatedOn,
        }
    }

@router.get("/")
def get_profile(request: Request, db: Session = Depends(get_db),user_data: dict = Depends(get_current_user)  ):
    profile = db.query(ProfileTable).filter(ProfileTable.userId == user_data.id).first()
    if not profile:
        return {"error": "Profile not found"}
       
    


    return {
        "profile": {
            "userId": profile.userId,
            "name": profile.name,
            "email": user_data.email,
            "phone": user_data.phone,
            "gender": profile.gender,
            "dateOfBirth": profile.dateOfBirth,
            "designation": profile.designation,
            "companyName": profile.companyName,
            "profileImageUrl": profile.profileImageUrl,
            "profile_image_public_id": profile.image_public_id,
            "createdOn": profile.createdOn,
            "updatedOn": profile.updatedOn
        }
    }




