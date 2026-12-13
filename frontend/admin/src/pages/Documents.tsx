import { useState, useCallback } from 'react'
import './Documents.css'

interface Document {
  id: string
  filename: string
  status: 'pending' | 'processing' | 'indexed' | 'failed'
  chunkCount: number
  uploadedAt: string
}

function Documents() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [isUploading, setIsUploading] = useState(false)
  const [dragActive, setDragActive] = useState(false)

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true)
    } else if (e.type === 'dragleave') {
      setDragActive(false)
    }
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    
    const files = e.dataTransfer.files
    if (files.length > 0) {
      handleUpload(files[0])
    }
  }, [])

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      handleUpload(file)
    }
  }

  const handleUpload = async (file: File) => {
    setIsUploading(true)
    
    const formData = new FormData()
    formData.append('file', file)

    try {
      // TODO: API call
      console.log('Uploading:', file.name)
      await new Promise(resolve => setTimeout(resolve, 1000))
    } catch (error) {
      console.error('Upload failed:', error)
    } finally {
      setIsUploading(false)
    }
  }

  const handleDelete = (id: string) => {
    // TODO: API call to delete
    console.log('Deleting document:', id)
  }

  const getStatusLabel = (status: string) => {
    const labels: Record<string, string> = {
      pending: 'Pending',
      processing: 'Processing',
      indexed: 'Indexed',
      failed: 'Failed'
    }
    return labels[status] || status
  }

  return (
    <div className="documents">
      <div className="page-header">
        <h2>Knowledge Base</h2>
      </div>

      <div 
        className={`upload-area ${dragActive ? 'active' : ''}`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
      >
        <div className="upload-content">
          <svg className="upload-icon" viewBox="0 0 24 24">
            <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z"/>
          </svg>
          <p>Drag and drop PDF or TXT files here</p>
          <span>or</span>
          <label className="file-input-label">
            <input 
              type="file" 
              accept=".pdf,.txt,.md"
              onChange={handleFileSelect}
              disabled={isUploading}
            />
            Browse Files
          </label>
          {isUploading && <p className="uploading-text">Uploading...</p>}
        </div>
      </div>

      {documents.length === 0 ? (
        <div className="empty-state">
          <p>No documents yet. Upload your first document to create a knowledge base.</p>
        </div>
      ) : (
        <div className="documents-list">
          {documents.map(doc => (
            <div key={doc.id} className="document-card">
              <div className="document-icon">
                <svg viewBox="0 0 24 24">
                  <path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/>
                </svg>
              </div>
              <div className="document-info">
                <h4>{doc.filename}</h4>
                <div className="document-meta">
                  <span className={`status ${doc.status}`}>
                    {getStatusLabel(doc.status)}
                  </span>
                  <span>{doc.chunkCount} chunks</span>
                  <span>{new Date(doc.uploadedAt).toLocaleDateString()}</span>
                </div>
              </div>
              <button 
                className="delete-btn"
                onClick={() => handleDelete(doc.id)}
                title="Delete document"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default Documents
