
-- Database Systems Final Project Part II
-- MySQL 8.4 / Google Cloud SQL

CREATE DATABASE IF NOT EXISTS streaming_platform
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

USE streaming_platform;


-- ==========================================
-- 1. Independent Parent Tables
-- ==========================================

CREATE TABLE IF NOT EXISTS ACCOUNT (
    Email VARCHAR(255) NOT NULL,
    Pwd VARCHAR(255),
    Country VARCHAR(100),
    Created_date DATE,
    PRIMARY KEY (Email)
);

CREATE TABLE IF NOT EXISTS PLAN (
    Plan_Id INT NOT NULL,
    Plan_Name VARCHAR(100),
    Monthly_Price DECIMAL(10,2),
    Max_Profiles INT,
    Currency VARCHAR(10),
    Country VARCHAR(100),
    PRIMARY KEY (Plan_Id)
);

CREATE TABLE IF NOT EXISTS CONTENT (
    Content_Id INT NOT NULL,
    Name VARCHAR(255),
    Release_Date DATE,
    Description TEXT,
    Age_Rating VARCHAR(30),
    PRIMARY KEY (Content_Id)
);

CREATE TABLE IF NOT EXISTS `CAST` (
    Cast_Id INT NOT NULL,
    Name VARCHAR(255),
    PRIMARY KEY (Cast_Id)
);

CREATE TABLE IF NOT EXISTS GENRE (
    Genre_Id INT NOT NULL,
    Name VARCHAR(100),
    PRIMARY KEY (Genre_Id)
);


-- ==========================================
-- 2. Tables Depending on Parent Tables
-- ==========================================

CREATE TABLE IF NOT EXISTS ACCOUNT_ALIAS (
    Alias_Id INT NOT NULL,
    Email VARCHAR(255) NOT NULL,
    Source_System VARCHAR(100),
    Original_Email VARCHAR(255),
    Load_Date DATE,
    PRIMARY KEY (Alias_Id, Email),
    FOREIGN KEY (Email) REFERENCES ACCOUNT(Email)
);

CREATE TABLE IF NOT EXISTS PROFILE (
    Profile_Id INT NOT NULL,
    Email VARCHAR(255) NOT NULL,
    Profile_Name VARCHAR(100),
    Language VARCHAR(50),
    PRIMARY KEY (Profile_Id, Email),
    FOREIGN KEY (Email) REFERENCES ACCOUNT(Email)
);

CREATE TABLE IF NOT EXISTS SUBSCRIPTION (
    Sub_Id INT NOT NULL,
    Start_Date DATE,
    End_Date DATE,
    Status VARCHAR(30),
    Email VARCHAR(255),
    Plan_Id INT,
    PRIMARY KEY (Sub_Id),
    FOREIGN KEY (Email) REFERENCES ACCOUNT(Email),
    FOREIGN KEY (Plan_Id) REFERENCES PLAN(Plan_Id)
);

CREATE TABLE IF NOT EXISTS MOVIE (
    Content_Id INT NOT NULL,
    Duration INT,
    PRIMARY KEY (Content_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS TV_SERIES (
    Content_Id INT NOT NULL,
    Series_Status VARCHAR(50),
    PRIMARY KEY (Content_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS CLASSIFIED_AS (
    Genre_Id INT NOT NULL,
    Content_Id INT NOT NULL,
    PRIMARY KEY (Genre_Id, Content_Id),
    FOREIGN KEY (Genre_Id) REFERENCES GENRE(Genre_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS FEATURES (
    Cast_Id INT NOT NULL,
    Content_Id INT NOT NULL,
    PRIMARY KEY (Cast_Id, Content_Id),
    FOREIGN KEY (Cast_Id) REFERENCES `CAST`(Cast_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS CONTENT_EXTERNAL_ID (
    Content_Id INT NOT NULL,
    Source_System VARCHAR(100),
    External_Id VARCHAR(100),
    Content_Type VARCHAR(30),
    PRIMARY KEY (Content_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS CONTENT_ASSET (
    Asset_Id INT NOT NULL,
    Content_Id INT,
    Asset_Type VARCHAR(50),
    File_Path VARCHAR(1024),
    File_Format VARCHAR(30),
    Load_Date DATE,
    PRIMARY KEY (Asset_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS CONTENT_INSIGHT (
    Content_Id INT NOT NULL,
    Avg_Sentiment DECIMAL(6,4),
    Top_Keywords TEXT,
    Review_Count INT,
    Updated_Date DATE,
    PRIMARY KEY (Content_Id),
    FOREIGN KEY (Content_Id) REFERENCES CONTENT(Content_Id)
);


-- ==========================================
-- 3. Further Dependent Tables
-- ==========================================

CREATE TABLE IF NOT EXISTS PAYMENT (
    Payment_Id INT NOT NULL,
    Pay_Date DATE,
    Amount DECIMAL(10,2),
    Method VARCHAR(50),
    Status VARCHAR(30),
    Sub_Id INT,
    PRIMARY KEY (Payment_Id),
    FOREIGN KEY (Sub_Id) REFERENCES SUBSCRIPTION(Sub_Id)
);

CREATE TABLE IF NOT EXISTS SEASON (
    Content_Id INT NOT NULL,
    Season_Id INT NOT NULL,
    Release_Date DATE,
    Title VARCHAR(255),
    Season_Num INT,
    PRIMARY KEY (Content_Id, Season_Id),
    FOREIGN KEY (Content_Id) REFERENCES TV_SERIES(Content_Id)
);

CREATE TABLE IF NOT EXISTS EPISODE (
    Content_Id INT NOT NULL,
    Season_Id INT NOT NULL,
    Episode_Id INT NOT NULL,
    Description TEXT,
    Release_Date DATE,
    Duration INT,
    Title VARCHAR(255),
    Episode_Num INT,
    PRIMARY KEY (Content_Id, Season_Id, Episode_Id),
    FOREIGN KEY (Content_Id, Season_Id)
        REFERENCES SEASON(Content_Id, Season_Id)
);

CREATE TABLE IF NOT EXISTS RATING (
    Rating_Id INT NOT NULL,
    Score DECIMAL(4,2),
    `Date` DATE,
    Profile_Id INT,
    Email VARCHAR(255),
    Content_Id INT,
    PRIMARY KEY (Rating_Id),
    FOREIGN KEY (Profile_Id, Email)
        REFERENCES PROFILE(Profile_Id, Email),
    FOREIGN KEY (Content_Id)
        REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS RECOMMENDATION (
    Rec_Id INT NOT NULL,
    Rec_Date DATE,
    Rec_Score DECIMAL(8,4),
    Rec_Reason TEXT,
    Profile_Id INT,
    Email VARCHAR(255),
    Content_Id INT,
    PRIMARY KEY (Rec_Id),
    FOREIGN KEY (Profile_Id, Email)
        REFERENCES PROFILE(Profile_Id, Email),
    FOREIGN KEY (Content_Id)
        REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS REVIEW (
    Review_Id INT NOT NULL,
    Profile_Id INT,
    Email VARCHAR(255),
    Content_Id INT,
    File_Path VARCHAR(1024),
    Review_Date DATE,
    PRIMARY KEY (Review_Id),
    FOREIGN KEY (Profile_Id, Email)
        REFERENCES PROFILE(Profile_Id, Email),
    FOREIGN KEY (Content_Id)
        REFERENCES CONTENT(Content_Id)
);

CREATE TABLE IF NOT EXISTS WATCH_HISTORY (
    Profile_Id INT NOT NULL,
    Email VARCHAR(255) NOT NULL,
    Watch_Id INT NOT NULL,
    Start_Time DATETIME,
    End_Time DATETIME,
    Progress DECIMAL(5,2),
    Completed BOOLEAN,
    Content_Id INT,
    Season_Id INT,
    Episode_Id INT,
    PRIMARY KEY (Profile_Id, Email, Watch_Id),
    FOREIGN KEY (Profile_Id, Email)
        REFERENCES PROFILE(Profile_Id, Email),
    FOREIGN KEY (Content_Id)
        REFERENCES CONTENT(Content_Id),
    FOREIGN KEY (Content_Id, Season_Id, Episode_Id)
        REFERENCES EPISODE(Content_Id, Season_Id, Episode_Id)
);

CREATE TABLE IF NOT EXISTS RECOMMENDATION_INTERSECTION (
    Intersec_Id INT NOT NULL,
    Intersec_Date DATETIME,
    Intersec_Type VARCHAR(50),
    Rec_Id INT,
    PRIMARY KEY (Intersec_Id),
    FOREIGN KEY (Rec_Id)
        REFERENCES RECOMMENDATION(Rec_Id)
);


-- ==========================================
-- 4. Verify Tables
-- ==========================================

SHOW TABLES;
