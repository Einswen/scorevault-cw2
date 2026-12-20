-- Only initialise an empty database. Never drop a table on resume.
IF OBJECT_ID('dbo.scores', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.scores (
        id INT IDENTITY(1,1) PRIMARY KEY,
        title NVARCHAR(200) NOT NULL CHECK (LEN(LTRIM(title)) > 0),
        composer NVARCHAR(200) NOT NULL CHECK (LEN(LTRIM(composer)) > 0),
        instrument NVARCHAR(100), genre NVARCHAR(100), key_signature NVARCHAR(20),
        difficulty INT CHECK (difficulty BETWEEN 1 AND 5),
        description NVARCHAR(1000),
        license_type NVARCHAR(20) NOT NULL CHECK (license_type IN ('ORIGINAL','PUBLIC_DOMAIN','LICENSED','CLASSROOM_ONLY')),
        score_access VARCHAR(10) NOT NULL DEFAULT 'PRIVATE' CHECK (score_access IN ('PUBLIC','PRIVATE')),
        score_evidence NVARCHAR(200),
        score_file_name NVARCHAR(255), score_blob_path NVARCHAR(500),
        score_sha256 CHAR(64), score_bytes INT,
        video_license NVARCHAR(20) CHECK (video_license IN ('ORIGINAL','PUBLIC_DOMAIN','LICENSED')),
        video_access VARCHAR(10) NOT NULL DEFAULT 'PRIVATE' CHECK (video_access IN ('PUBLIC','PRIVATE')),
        video_evidence NVARCHAR(200),
        video_file_name NVARCHAR(255), video_blob_path NVARCHAR(500),
        video_sha256 CHAR(64), video_bytes INT,
        status VARCHAR(20) NOT NULL DEFAULT 'READY' CHECK (status IN ('UPLOAD_PENDING','READY','DELETE_PENDING','FAILED')),
        created_at DATETIME2(6) NOT NULL DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(6) NOT NULL DEFAULT SYSUTCDATETIME(),
        CHECK (score_access <> 'PUBLIC' OR (NULLIF(TRIM(score_evidence),'') IS NOT NULL AND license_type <> 'CLASSROOM_ONLY')),
        CHECK (video_access <> 'PUBLIC' OR (NULLIF(TRIM(video_evidence),'') IS NOT NULL AND video_license IS NOT NULL))
    );
    CREATE INDEX ix_catalogue ON dbo.scores(status,id DESC) INCLUDE(instrument,difficulty,license_type);
    CREATE UNIQUE INDEX uq_score_path ON dbo.scores(score_blob_path) WHERE score_blob_path IS NOT NULL;
    CREATE UNIQUE INDEX uq_video_path ON dbo.scores(video_blob_path) WHERE video_blob_path IS NOT NULL;
END;
GO
IF COL_LENGTH('dbo.scores','score_access') IS NULL
    THROW 50001, 'Existing schema differs. Back up and migrate before running this release.', 1;
GO

-- Teaching layer: teacher/student accounts, bindings, assignments, submissions and notifications.
-- Records of different kinds share one table; the JSON payload carries kind-specific fields.
IF OBJECT_ID('dbo.classroom', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.classroom (
        id INT IDENTITY(1,1) PRIMARY KEY,
        kind VARCHAR(20) NOT NULL,
        owner_id INT NULL,
        ref_id INT NULL,
        status VARCHAR(20) NULL,
        payload NVARCHAR(MAX) NOT NULL,
        file_name NVARCHAR(255), blob_path NVARCHAR(500),
        file_sha256 CHAR(64), file_bytes INT,
        created_at DATETIME2(6) NOT NULL DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2(6) NULL
    );
    CREATE INDEX ix_classroom_kind ON dbo.classroom(kind, id DESC);
END;
GO
IF COL_LENGTH('dbo.scores','owner_id') IS NULL
    ALTER TABLE dbo.scores ADD owner_id INT NULL;
GO

-- An upload is published only once. Interrupted 'uploading' rows do not block retries.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.classroom') AND name='uq_published_submission')
    CREATE UNIQUE INDEX uq_published_submission ON dbo.classroom(ref_id)
    WHERE kind='submission' AND blob_path IS NOT NULL;
GO
