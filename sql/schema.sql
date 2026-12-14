-- ScoreVault — Azure SQL schema (COM682 CW2)
-- Run against the ScoreVault database after creation.

IF OBJECT_ID('dbo.scores', 'U') IS NOT NULL DROP TABLE dbo.scores;
GO

CREATE TABLE dbo.scores (
    id               INT IDENTITY(1,1) PRIMARY KEY,
    title            NVARCHAR(200)  NOT NULL,
    composer         NVARCHAR(200)  NOT NULL,
    instrument       NVARCHAR(100)  NULL,
    genre            NVARCHAR(100)  NULL,
    difficulty       INT             NULL,          -- 1..5
    key_signature    NVARCHAR(20)   NULL,
    license_type     NVARCHAR(20)   NOT NULL CONSTRAINT df_scores_license DEFAULT 'LICENSED', -- PUBLIC_DOMAIN | LICENSED | CLASSROOM_ONLY
    description      NVARCHAR(1000) NULL,
    score_file_name  NVARCHAR(255)  NULL,
    score_blob_path  NVARCHAR(500)  NULL,          -- scores/<id>/<filename>
    video_file_name  NVARCHAR(255)  NULL,
    video_blob_path  NVARCHAR(500)  NULL,          -- videos/<id>/<filename>
    status           NVARCHAR(20)   NOT NULL CONSTRAINT df_scores_status DEFAULT 'READY',
    created_at       DATETIME2      NOT NULL CONSTRAINT df_scores_created DEFAULT SYSUTCDATETIME(),
    updated_at       DATETIME2      NOT NULL CONSTRAINT df_scores_updated DEFAULT SYSUTCDATETIME()
);
GO

CREATE INDEX ix_scores_instrument ON dbo.scores (instrument);
CREATE INDEX ix_scores_license    ON dbo.scores (license_type);
GO
