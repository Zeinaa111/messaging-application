# messaging-application

A Python client-server messaging system developed . The application implements a custom JSON-over-TCP protocol with newline message framing, supporting secure authentication, real-time text communication, Base64-encoded file transfers, and bidirectional contact management. All data is stored in an SQLite database. Built entirely with the Python standard library.

# Features
- Secure registration & login (salted password hashing)
- Real-time text messaging with online/offline delivery
- File transfer with configurable size limits & path sanitisation
- Contact request & acceptance workflow
- Thread-safe server handling multiple concurrent clients
- Structured logging & robust error handling

# Structure

common/        Shared config loader & JSON protocol encoder/decoder

server/        Socket listener, SQLite wrapper, auth & file handlers

client/        CLI interface & background receiver thread

uploads/       Received files storage
