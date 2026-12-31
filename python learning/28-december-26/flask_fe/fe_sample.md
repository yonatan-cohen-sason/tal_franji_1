# FrontEnd server sample using Python Flask

In order for the students to write a front end server for the LoRaText project - we want an example frontend server.

## Technical requirements
* Uses Flask framework
* uses json files and portalock for data persistence
* Use as few files, simple directory structure as possible.  e.g. keep templates as inline strings. This allows for better distribution.
* work inside the `~/venv/lora` venv

## Funcionality
a cookie with UUID is used to identify the session.
When the session is new/created - a login screen is presented.
Each session is persisted via cookie_XXXXXXX.json file in the data folder.
Password file is a json file with user name and salted (salt is a contant string), MD5 of the password. Provide a separate command line script to add a user+password to this file (with command line arguments for the username and password). File path: `data/users.json`
After login the session is associated with the user name (via the cookie_XXXXXX.json file).
A logged in user is presented with a very simple form to send a message. There is a select pulldown list for the `To:` field and a single line text input for the message body. A single button submits the message.
The form submit handler just logs the action and does nothing more.

The `To:` field is populated from a dummy array in the code containing `["Alice", "Bob", "Charlie", "Dave"]

### `Alive` functionality
In the send-message page there is a javascript timer that calls `/alive` handler at the front end every 30-60 seconds. There is a UI text on the page that is labled "Notifications:" and shows the short text returned from the `/alive` handler. As a place holder server returns "no messages" text.


