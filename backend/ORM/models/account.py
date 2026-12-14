from sqlalchemy import Column, String, Integer, Date, ForeignKey
from sqlalchemy.orm import relationship

from ..database import Base


class Account(Base):
    __tablename__ = "ACCOUNT"

    Email = Column(String(255), primary_key=True)
    Pwd = Column(String(255), nullable=True)
    Country = Column(String(100), nullable=True)
    Created_date = Column(Date, nullable=True)

    profiles = relationship(
        "Profile",
        back_populates="account"
    )


class Profile(Base):
    __tablename__ = "PROFILE"

    Profile_Id = Column(
        Integer,
        primary_key=True,
        autoincrement=False
    )

    Email = Column(
        String(255),
        ForeignKey("ACCOUNT.Email"),
        primary_key=True
    )

    Profile_Name = Column(String(100), nullable=True)
    Language = Column(String(50), nullable=True)

    account = relationship(
        "Account",
        back_populates="profiles"
    )