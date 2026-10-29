// 1. Allman Style (дужка на новому рядку)
void processData(const Buffer& buf) 
{
    if (buf.isValid())
    {
        execute();
    }
}

// 2. K&R Style (дужка на поточному рядку)
void processData(const Buffer& buf) {
    if (buf.isValid()) {
        execute();
    }
}