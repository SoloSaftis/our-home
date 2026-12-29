# Privacy check

For anybody who builds on this with a real home nearby, and wants to share the result.

```sh
python3 tools/privacy_check.py PRIVATE_FOLDER --words LIST
```

`PRIVATE_FOLDER` is your private copy: the home file, notes and code. The check makes its list of private words from it each time, in memory only. `LIST` is optional: your own words, one on each line, kept outside this folder. Put names, street, town and suppliers in it.

It looks through all files, the whole git history and the names in it, and stops with an error if it finds anything. It also finds a private file that was copied unchanged.

If it finds a word that you have looked at and know is harmless, name it for that one run: `KNOWN_OK=charlie,david,maya`. Those three are in three.js, as the name of a way to calculate light, a programmer and a drawing program.

It cannot see:

- what a picture shows. It lists the pictures, and a person must look at each one
- a private word that is not in the private folder or your list
- an everyday word, such as "bedroom"
