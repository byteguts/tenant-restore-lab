CREATE TABLE firms (id int PRIMARY KEY, name text NOT NULL);
CREATE TABLE projects (
 firm int REFERENCES firms(id) ON DELETE CASCADE,
 id int, name text NOT NULL, PRIMARY KEY(firm,id));
CREATE TABLE tasks (
 firm int, project int, id int, title text NOT NULL, state text NOT NULL, owner_name text NOT NULL,
 PRIMARY KEY(firm, project,id),
 FOREIGN KEY(firm,project) REFERENCES projects(firm,id) ON DELETE CASCADE);
CREATE TABLE notes (
 firm int, project int, task int, id int, body text NOT NULL,
 PRIMARY KEY(firm,project,task,id),
 FOREIGN KEY(firm,project,task) REFERENCES tasks(firm,project,id) ON DELETE CASCADE);
INSERT INTO firms VALUES (1,'Forma'),(2,'Nord');
INSERT INTO projects VALUES (1,11,'Online store'),(1,12,'Mobile app'),(1,13,'Partner portal'),(2,21,'Payments');
INSERT INTO tasks VALUES
 (1,11,101,'Deploy shopping cart','Done','Alex'),
 (1,11,102,'Test discount codes','In progress','Adam'),
 (1,11,103,'Fix product filters','To do','Chris'),
 (1,12,104,'Add sign-in','In progress','Alex'),
 (1,13,105,'Export invoices','To do','Chris'),
 (2,21,201,'Fix payment refunds','In progress','Eva'),
 (2,21,202,'Add card payments','Done','Mark'),
 (2,21,203,'Update daily report','To do','Anna');
INSERT INTO notes VALUES
 (1,11,101,1,'Cart deployed to production.'),
 (2,21,201,1,'Fix deployed. Waiting for test results.');